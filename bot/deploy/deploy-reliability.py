"""Scoped, reversible update of the existing paired Columbus listener.

Preserves routing, credentials, activation time and all delivery holds. No
provisioning, history retrieval, re-pairing or uncertain-message replay.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import re
import sqlite3
import subprocess
import sys
import time

RUNTIME_FILES = ('bot/columbus-runtime.mjs', 'bot/columbus-policy.mjs', 'bot/session-activity.mjs', 'bot/operations.mjs', 'bot/deploy/whatsapp-watchdog.py')
UNITS = ('stacksignal-whatsapp-watchdog.service', 'stacksignal-whatsapp-watchdog.timer')


def validate_request(request):
    if request.get('operation') != 'columbus_reliability' or not re.fullmatch(r'[a-f0-9]{40}', request.get('sha', '')):
        raise RuntimeError('Invalid reliability request')


def main():
    os.umask(0o077)
    if os.geteuid() != 0:
        raise RuntimeError('Root required')
    request = json.loads(sys.stdin.buffer.read(16385)); validate_request(request)
    source = Path('/opt/stacksignal-pairing'); runtime = Path('/opt/stacksignal')
    base = Path('/var/lib/stacksignal-bot'); user = pwd.getpwnam('stacksignal')
    cfg_path = base / 'openclaw/openclaw.json'; env_path = Path('/etc/stacksignal/bot.env')
    run_as = ['runuser', '-u', 'stacksignal', '--', 'env', 'HOME=' + str(base),
              'PATH=/opt/node/bin:/usr/local/bin:/usr/bin:/bin',
              'OPENCLAW_STATE_DIR=' + str(base / 'openclaw'), 'OPENCLAW_CONFIG_PATH=' + str(cfg_path)]
    report = {'status': 'incomplete', 'stage': 'preflight', 'uncertain_replayed': 0}
    saved = []; modified = False; timer_was_enabled = False

    def command(args, *, timeout=60, data=None, env=None):
        result = subprocess.run(args, input=data, capture_output=True, timeout=timeout, env={**os.environ, **(env or {})})
        if result.returncode:
            raise RuntimeError('Host command failed')
        return result.stdout

    def runtime_state():
        with sqlite3.connect((base / 'columbus.sqlite').as_uri() + '?mode=ro', uri=True) as db:
            db.row_factory = sqlite3.Row
            return {**dict(db.execute('select * from runtime_state where singleton=1').fetchone()),
                    **dict(db.execute('select * from session_state where singleton=1').fetchone())}

    def wait_ready(since):
        # A long-blocked account can have thousands of server-held envelopes.
        # ACK-only draining is real progress; allow a bounded recovery window
        # before rollback, while still requiring a current connected heartbeat.
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            try:
                state = runtime_state()
            except (sqlite3.Error, TypeError):
                # The new listener creates its additive session table on start.
                state = {}
            now = int(time.time() * 1000)
            if (state.get('connected') == 1 and 0 <= now - state.get('heartbeat_at', 0) <= 120000
                    and state.get('heartbeat_at', 0) >= since and state.get('activity_at', 0) >= since
                    and 0 <= now - state.get('activity_at', 0) <= 600000 and state.get('activity_error') == 0
                    and state.get('receive_ready') == 1):
                return state
            time.sleep(3)
        report['runtime_state'] = state
        raise RuntimeError('Connection/activity/incoming queue verification failed')

    def held_digest():
        with sqlite3.connect((base / 'deliveries.sqlite').as_uri() + '?mode=ro', uri=True) as db:
            rows = db.execute("select * from deliveries where phase='uncertain' order by id").fetchall()
            return {'count': len(rows), 'sha256': hashlib.sha256(json.dumps(rows).encode()).hexdigest()}

    def save(dest):
        prior = dest.read_bytes() if dest.exists() else None
        stat = dest.stat() if dest.exists() else None
        saved.append((dest, prior, stat))
        if prior is not None:
            name = backup / str(dest).lstrip('/'); name.parent.mkdir(parents=True, exist_ok=True); name.write_bytes(prior)

    try:
        env_bytes = env_path.read_bytes(); cfg_bytes = cfg_path.read_bytes()
        env = dict(line.split('=', 1) for line in env_bytes.decode().splitlines() if '=' in line and not line.startswith('#'))
        cfg = json.loads(cfg_bytes); wa = cfg.get('channels', {}).get('whatsapp', {})
        if (env.get('COLUMBUS_ENABLED') != 'true' or not re.fullmatch(r'\d{5,30}(?:-\d{5,20})?@g\.us', env.get('WHATSAPP_GROUP_JID', ''))
                or wa.get('dmPolicy') != 'disabled' or wa.get('groupPolicy') != 'disabled' or cfg.get('tools', {}).get('deny') != ['*']):
            raise RuntimeError('Existing fixed-group boundary required')
        identity = json.loads((base / 'openclaw/credentials/whatsapp/default/creds.json').read_text())
        report['identity'] = {'registered': bool(identity.get('registered')), 'has_name': bool(identity.get('me', {}).get('name'))}
        if not identity.get('registered'):
            raise RuntimeError('Existing paired session required')
        plugin = json.loads(command(run_as + ['/opt/node/bin/openclaw', 'plugins', 'inspect', 'whatsapp', '--json']))
        install = plugin.get('install', {})
        if install.get('resolvedName') != '@openclaw/whatsapp' or (install.get('resolvedVersion') or install.get('version')) != '2026.10.3':
            raise RuntimeError('Pinned plugin required')
        plugin_root = Path(install['installPath']).resolve()
        if not plugin_root.is_relative_to(base / 'openclaw'):
            raise RuntimeError('Unexpected plugin root')
        socket = plugin_root / 'dist/.setup/socket-close-DU7eerAa.mjs'
        spec = importlib.util.spec_from_file_location('boundary_patch', source / 'bot/deploy/patch-whatsapp-boundary.py')
        patch = importlib.util.module_from_spec(spec); spec.loader.exec_module(patch)
        if socket.read_text() != patch.patched_source(socket.with_name(socket.name + '.stacksignal-original').read_text()):
            raise RuntimeError('Reviewed live-version boundary required')
        with sqlite3.connect((base / 'columbus.sqlite').as_uri() + '?mode=ro', uri=True) as db:
            if db.execute("select count(*) from questions where status in ('accepted','sending')").fetchone()[0]:
                raise RuntimeError('A question is in progress')
            receipt_path = base / 'recovery-2026-12-06/announcement.json'
            if receipt_path.exists():
                receipt = json.loads(receipt_path.read_text())
                row = db.execute('select status,created_at,error_code from questions where id=?', (receipt.get('message_id'),)).fetchone()
                report['recovery_announcement_echo'] = {'matched_question': bool(row), 'sent_at': receipt.get('sent_at'),
                    'question': dict(zip(('status', 'created_at', 'error_code'), row)) if row else None}
        backup = Path('/var/backups/stacksignal') / ('reliability-' + request['sha']); backup.mkdir(mode=0o700, parents=True, exist_ok=False)
        timer_was_enabled = subprocess.run(['systemctl', 'is-enabled', '--quiet', UNITS[1]], capture_output=True).returncode == 0
        if timer_was_enabled:
            command(['systemctl', 'stop', UNITS[1], UNITS[0]])
        modified = True
        command(['systemctl', 'stop', 'stacksignal-bot', 'stacksignal-openclaw'], timeout=300)
        for name in ('deliveries.sqlite', 'columbus.sqlite'):
            with sqlite3.connect((base / name).as_uri() + '?mode=ro', uri=True) as src, sqlite3.connect(backup / name) as dst:
                src.backup(dst)
        held_before = held_digest()
        report['stage'] = 'install_listener'
        for name in RUNTIME_FILES:
            if name.endswith('.mjs'):
                command(['/opt/node/bin/node', '--check', str(source / name)])
            dest = runtime / name; save(dest); dest.write_bytes((source / name).read_bytes()); dest.chmod(0o644)
        for name in (name for name in RUNTIME_FILES if name.endswith('.mjs')):
            dest = plugin_root / 'stacksignal' / name; save(dest); dest.write_bytes((source / name).read_bytes())
            os.chown(dest, user.pw_uid, user.pw_gid); dest.chmod(0o644)
        for name in UNITS:
            dest = Path('/etc/systemd/system') / name; save(dest); dest.write_bytes((source / 'bot/deploy' / name).read_bytes()); dest.chmod(0o644)
        command(['systemctl', 'daemon-reload'])
        started = int(time.time() * 1000)
        command(['systemctl', 'start', 'stacksignal-openclaw', 'stacksignal-bot'])
        report['stage'] = 'verify_activity'; report['runtime_state'] = wait_ready(started)
        with sqlite3.connect((base / 'columbus.sqlite').as_uri() + '?mode=ro', uri=True) as db:
            report['receive_counters'] = [dict(zip(('code', 'n', 'last_seen'), row))
                for row in db.execute('select code,n,last_seen from receive_counters order by code')]
        report['stage'] = 'verify_model_and_catalog'
        smoke_env = {k: env[k] for k in ('WHATSAPP_WEBHOOK_SECRET', 'WHATSAPP_APP_ORIGIN', 'OLLAMA_MODEL') if k in env}
        smoke = json.loads(command(run_as + ['/opt/node/bin/node', str(source / 'bot/deploy/columbus-answer-smoke.mjs')], timeout=400, env=smoke_env))
        if smoke.get('status') != 'ready' or smoke.get('catalog_verified') is not True or smoke.get('group_messages_sent') != 0:
            raise RuntimeError('Synthetic answer verification failed')
        report['answer_verification'] = smoke
        report['stage'] = 'verify_echo_suppression'
        canary = {'sha': request['sha'], 'destination': {'group_verified': True, 'group_name': 'StackSignal', 'group_jid': env['WHATSAPP_GROUP_JID']}}
        smoke = json.loads(command(run_as + ['/opt/node/bin/node', str(source / 'bot/deploy/columbus-smoke.mjs')], data=json.dumps(canary).encode(), timeout=80))
        if smoke.get('status') != 'sent' or smoke.get('echo_suppressed') is not True:
            raise RuntimeError('Outbound echo verification failed')
        report['outbound_verification'] = smoke
        report['stage'] = 'verify_restart'
        started = int(time.time() * 1000)
        command(['systemctl', 'restart', 'stacksignal-openclaw']); report['runtime_state'] = wait_ready(started)
        command(['systemctl', 'enable', '--now', UNITS[1]])
        command(['systemctl', 'start', UNITS[0]], timeout=110)
        journal = command(['journalctl', '-u', UNITS[0], '-n', '15', '--no-pager', '-o', 'cat']).decode()
        watchdog_rows = []
        for line in journal.splitlines():
            try:
                row = json.loads(line)
                if row.get('event') == 'whatsapp_watchdog':
                    watchdog_rows.append(row)
            except (ValueError, AttributeError):
                pass
        if not watchdog_rows or watchdog_rows[-1].get('heartbeat_read') is not True or watchdog_rows[-1].get('action') not in ('healthy', 'service_grace'):
            raise RuntimeError('Sandboxed watchdog verification failed')
        report['watchdog_verification'] = watchdog_rows[-1]
        if held_digest() != held_before or env_path.read_bytes() != env_bytes or cfg_path.read_bytes() != cfg_bytes:
            raise RuntimeError('Protected state changed')
        report['held_deliveries_preserved'] = held_before['count']
        report['services'] = {name: subprocess.run(['systemctl', 'is-active', '--quiet', name]).returncode == 0
            for name in ('stacksignal-bot', 'stacksignal-openclaw', 'ollama', 'caddy', UNITS[1])}
        if not all(report['services'].values()):
            raise RuntimeError('Service verification failed')
        report.update(status='ready', stage='complete', configuration_preserved=True, paired_preserved=True, runtime_sha=request['sha'])
        Path('/etc/stacksignal/reliability-source').write_text(request['sha'] + '\n')
    except Exception as error:
        report['error_type'] = type(error).__name__
        # All RuntimeError messages in this helper are fixed diagnostic strings.
        if isinstance(error, RuntimeError):
            report['error_code'] = str(error)[:200]
        if modified:
            subprocess.run(['systemctl', 'stop', UNITS[1], UNITS[0]], capture_output=True, timeout=120)
            if not timer_was_enabled:
                subprocess.run(['systemctl', 'disable', UNITS[1]], capture_output=True, timeout=30)
            subprocess.run(['systemctl', 'stop', 'stacksignal-bot', 'stacksignal-openclaw'], timeout=300)
            for dest, prior, stat in reversed(saved):
                if prior is None:
                    dest.unlink(missing_ok=True)
                else:
                    dest.write_bytes(prior); os.chown(dest, stat.st_uid, stat.st_gid); dest.chmod(stat.st_mode & 0o777)
            subprocess.run(['systemctl', 'daemon-reload'], timeout=30)
            report['rolled_back'] = True
            subprocess.run(['systemctl', 'start', 'stacksignal-openclaw', 'stacksignal-bot'], timeout=60)
        if timer_was_enabled:
            subprocess.run(['systemctl', 'start', UNITS[1]], timeout=30)
    finally:
        script = "import{readFileSync}from'node:fs';import{encryptPrivateResult}from'/opt/stacksignal-pairing/bot/deploy/pair-phone.mjs';const x=JSON.parse(readFileSync(0,'utf8'));console.log(JSON.stringify(encryptPrivateResult(x.result,x.request)));"
        envelope = json.loads(command(['/opt/node/bin/node', '--input-type=module', '-e', script], data=json.dumps({'request': request, 'result': report}).encode()))
        envelope['operation_ok'] = report.get('status') == 'ready'
        print(json.dumps(envelope))


if __name__ == '__main__':
    main()
