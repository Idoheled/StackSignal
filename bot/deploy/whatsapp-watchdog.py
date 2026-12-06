"""Recover an abandoned listener, never a logged-out or replaced session.

No credentials, message bodies, network calls, or delivery queue mutations.
The root-owned timer only restarts the existing gateway after a five-minute
grace period, at most three times per hour. State survives timer invocations.
"""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time

TERMINAL_CODES = {401, 403, 440}


def decide(state, heartbeat, *, now, service_active, service_age):
    state = dict(state)
    attempts = [t for t in state.get('attempts', []) if 0 <= now - t < 3600]
    state['attempts'] = attempts
    if not service_active or service_age < 300:
        state.pop('unhealthy_since', None)
        return 'service_grace', state
    if heartbeat and heartbeat.get('disconnect_code') in TERMINAL_CODES:
        return 'owner_action_required', state
    activity_ok = heartbeat and ('activity_at' not in heartbeat or
        (-5 <= now - heartbeat['activity_at'] / 1000 <= 24 * 3600 and heartbeat.get('activity_error', 0) == 0))
    receive_ok = heartbeat and heartbeat.get('receive_ready', 1) == 1
    if heartbeat and heartbeat.get('connected') == 1 and -5 <= now - heartbeat.get('heartbeat_at', 0) / 1000 <= 120 and activity_ok and receive_ok:
        state.pop('unhealthy_since', None)
        return 'healthy', state
    since = state.setdefault('unhealthy_since', now)
    if now < since:
        state['unhealthy_since'] = now
        return 'clock_changed', state
    if now - since < 300:
        return 'connection_grace', state
    if len(attempts) >= 3 or (attempts and now - attempts[-1] < 600):
        return 'retry_limited', state
    state['attempts'].append(now)
    state['unhealthy_since'] = now
    return 'restart', state


def main():
    os.umask(0o077)
    state_path = Path('/var/lib/stacksignal-watchdog/state.json')
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    # Do not undo an administrator's stop or interrupt service startup.
    info = subprocess.run(['systemctl', 'show', 'stacksignal-openclaw',
                           '--property=ActiveState,ActiveEnterTimestampMonotonic'],
                          check=True, capture_output=True, text=True, timeout=10)
    service = dict(line.split('=', 1) for line in info.stdout.splitlines() if '=' in line)
    age = time.monotonic() - int(service.get('ActiveEnterTimestampMonotonic') or 0) / 1_000_000
    heartbeat = None
    try:
        path = Path('/var/lib/stacksignal-bot/columbus.sqlite')
        with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=5) as db:
            db.row_factory = sqlite3.Row
            row = db.execute('select * from runtime_state where singleton=1').fetchone()
            if row:
                heartbeat = dict(row)
                if db.execute("select 1 from sqlite_master where name='session_state'").fetchone():
                    heartbeat.update(dict(db.execute('select * from session_state where singleton=1').fetchone()))
    except sqlite3.Error:
        pass
    action, state = decide(state, heartbeat, now=time.time(),
                           service_active=service.get('ActiveState') == 'active', service_age=age)
    # Save the attempt BEFORE restart, so a killed timer cannot cause a loop.
    temp = state_path.with_suffix('.tmp')
    temp.write_text(json.dumps(state)); temp.replace(state_path)
    print(json.dumps({'event': 'whatsapp_watchdog', 'action': action, 'heartbeat_read': bool(heartbeat)}))
    if action == 'restart':
        subprocess.run(['systemctl', 'restart', 'stacksignal-openclaw'], check=True, timeout=90)


if __name__ == '__main__':
    main()
