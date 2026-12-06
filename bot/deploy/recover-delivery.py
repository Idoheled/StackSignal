"""Install only delivery code and reconnect the existing, paired fixed-group host.

Never resets, re-pairs, changes routing, or replays an uncertain delivery.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time

FILES=('bot/server.mjs','bot/store.mjs','bot/worker.mjs','bot/operations.mjs')

def validate_request(request):
    if request.get('operation')!='delivery_recovery' or not re.fullmatch(r'[a-f0-9]{40}',request.get('sha','')):
        raise RuntimeError('Invalid delivery recovery request')

def main():
    os.umask(0o077)
    if os.geteuid()!=0:raise RuntimeError('Root required')
    request=json.loads(sys.stdin.buffer.read(16385));validate_request(request)
    base=Path('/var/lib/stacksignal-bot');source=Path('/opt/stacksignal-pairing');runtime=Path('/opt/stacksignal')
    report={'status':'incomplete','stage':'preflight','uncertain_replayed':0}
    saved={};stopped=False;installed=False
    def command(args,timeout=30,data=None):
        result=subprocess.run(args,input=data,capture_output=True,timeout=timeout)
        if result.returncode:raise RuntimeError('Host command failed')
        return result.stdout
    def heartbeat():
        with sqlite3.connect((base/'columbus.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            row=db.execute('select connected,heartbeat_at from runtime_state where singleton=1').fetchone()
        return bool(row and row[0]==1 and 0<=int(time.time()*1000)-row[1]<=120000)
    def counts():
        with sqlite3.connect((base/'deliveries.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            return dict(db.execute('select phase,count(*) from deliveries group by phase'))
    def channel_state():
        try:
            raw=command(['runuser','-u','stacksignal','--','env','HOME='+str(base),'PATH=/opt/node/bin:/usr/local/bin:/usr/bin:/bin',
                'OPENCLAW_STATE_DIR='+str(base/'openclaw'),'OPENCLAW_CONFIG_PATH='+str(base/'openclaw/openclaw.json'),
                '/opt/node/bin/openclaw','channels','status','--json'],timeout=25)
            value=json.loads(raw)
            rows=[]
            for item in value.get('channelAccounts',{}).get('whatsapp',[]):
                row={k:item.get(k) for k in ('enabled','configured','running','connected','lastConnectedAt','lastDisconnect')}
                # Provider diagnostics can contain account addresses. Keep only codes.
                disconnect=row.pop('lastDisconnect',None)
                if isinstance(disconnect,dict):row['disconnect_code']=disconnect.get('statusCode');row['disconnect_at']=disconnect.get('at')
                error=str(item.get('lastError') or '').lower()
                row['error_class']=[s for s in ('logged out','connection','timeout','retries','listener','unauthorized','forbidden') if s in error]
                rows.append(row)
            return rows
        except Exception:return [{'status':'diagnostic_unavailable'}]
    try:
        env_path=Path('/etc/stacksignal/bot.env');env_bytes=env_path.read_bytes()
        cfg_path=base/'openclaw/openclaw.json';cfg_bytes=cfg_path.read_bytes();cfg=json.loads(cfg_bytes)
        env=dict(line.split('=',1) for line in env_bytes.decode().splitlines() if '=' in line and not line.startswith('#'))
        if not re.fullmatch(r'\d{5,30}(?:-\d{5,20})?@g\.us',env.get('WHATSAPP_GROUP_JID','')) or env.get('COLUMBUS_ENABLED')!='true':
            raise RuntimeError('Existing group runtime required')
        wa=cfg.get('channels',{}).get('whatsapp',{})
        if wa.get('dmPolicy')!='disabled' or wa.get('groupPolicy')!='disabled' or cfg.get('tools',{}).get('deny')!=['*']:
            raise RuntimeError('Existing group boundary required')
        identity=json.loads((base/'openclaw/credentials/whatsapp/default/creds.json').read_text())
        if not identity.get('registered'):raise RuntimeError('Pairing recovery required')
        report['before']=counts();report['connected_before']=heartbeat();report['channel_before']=channel_state()
        backup=Path('/var/backups/stacksignal')/('delivery-'+request['sha'])
        backup.mkdir(mode=0o700,parents=True,exist_ok=False)
        for name in FILES:
            data=(source/name).read_bytes()
            command(['/opt/node/bin/node','--check',str(source/name)])
            saved[name]=(runtime/name).read_bytes()
            dest=backup/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(saved[name])
        report['stage']='install_delivery_gate'
        command(['systemctl','stop','stacksignal-bot','stacksignal-openclaw'],timeout=90);stopped=True
        # Preserve a consistent rollback checkpoint without copying paired credentials.
        for name in ('deliveries.sqlite','columbus.sqlite'):
            with sqlite3.connect((base/name).as_uri()+'?mode=ro',uri=True) as src,sqlite3.connect(backup/name) as dst:src.backup(dst)
        try:
            for name in FILES:
                dest=runtime/name;shutil.copyfile(source/name,dest);dest.chmod(0o644)
            installed=True
        except Exception:
            for name,data in saved.items():(runtime/name).write_bytes(data)
            raise
        command(['systemctl','start','stacksignal-openclaw','stacksignal-bot']);stopped=False
        report['stage']='verify_reconnect'
        for _ in range(40):
            if heartbeat():break
            time.sleep(3)
        report['connected_after']=heartbeat();report['after']=counts();report['channel_after']=channel_state()
        if env_path.read_bytes()!=env_bytes or cfg_path.read_bytes()!=cfg_bytes:raise RuntimeError('Configuration changed during recovery')
        report['services']={name:subprocess.run(['systemctl','is-active','--quiet',name]).returncode==0 for name in ('stacksignal-openclaw','stacksignal-bot','ollama','caddy')}
        report['code_sha256']={name:hashlib.sha256((runtime/name).read_bytes()).hexdigest() for name in FILES}
        Path('/etc/stacksignal/delivery-source').write_text(request['sha']+'\n')
        report.update(status='ready' if report['connected_after'] and all(report['services'].values()) else 'needs_attention',stage='complete',delivery_sha=request['sha'],configuration_preserved=True)
    except Exception as error:
        report['error_type']=type(error).__name__
    finally:
        if stopped:subprocess.run(['systemctl','start','stacksignal-openclaw','stacksignal-bot'],timeout=30)
        report['delivery_gate_installed']=installed
        script="import {readFileSync} from 'node:fs';import {encryptPrivateResult} from '/opt/stacksignal-pairing/bot/deploy/pair-phone.mjs';const x=JSON.parse(readFileSync(0,'utf8'));console.log(JSON.stringify(encryptPrivateResult(x.result,x.request)));"
        print(command(['/opt/node/bin/node','--input-type=module','-e',script],data=json.dumps({'request':request,'result':report}).encode()).decode().strip())

if __name__=='__main__':main()
