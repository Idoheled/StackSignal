"""Read-only runtime diagnostics. Never return messages, addresses or credentials."""
import json
import re
from pathlib import Path
import sqlite3
import subprocess
import sys

request=json.loads(sys.stdin.buffer.read(16385))
base=Path('/var/lib/stacksignal-bot')
log=subprocess.run(['journalctl','-u','stacksignal-openclaw','--since','2 hours ago','--no-pager','-o','cat'],capture_output=True,text=True,timeout=20).stdout
needles=['columbus_group_boundary_ready','failed to decrypt message','error in handling message','processing message','History sync is disabled','Connection is now AwaitingInitialSync','connection closed','bad mac','No session record','Key used already','receipient present, but msg not from me','No participant in group message']
report={'status':'ready','log_counts':{s:log.lower().count(s.lower()) for s in needles},'runtime_sha':Path('/etc/stacksignal/runtime-source').read_text().strip()}
for marker in ('delivery-source','reliability-source'):
 path=Path('/etc/stacksignal')/marker
 if path.exists():report[marker.replace('-','_')]=path.read_text().strip()
with sqlite3.connect((base/'columbus.sqlite').as_uri()+'?mode=ro',uri=True) as db:
 report['heartbeat']=dict(zip(('connected','heartbeat_at'),db.execute('select connected,heartbeat_at from runtime_state where singleton=1').fetchone()))
 if db.execute("select 1 from sqlite_master where name='session_state'").fetchone():
  report['session']=dict(zip(('disconnect_code','activity_at','activity_error'),db.execute('select disconnect_code,activity_at,activity_error from session_state where singleton=1').fetchone()))
 report['questions']=[dict(zip(['status','created_at','error_code'],row)) for row in db.execute('select status,created_at,error_code from questions order by created_at desc limit 15')]
 recovery=base/'recovery-2026-12-06/announcement.json'
 if recovery.exists():
  receipt=json.loads(recovery.read_text())
  row=db.execute('select status,created_at,error_code from questions where id=?',(receipt.get('message_id'),)).fetchone()
  report['recovery_announcement_echo']={'matched_question':bool(row),'sent_at':receipt.get('sent_at'),'question':dict(zip(['status','created_at','error_code'],row)) if row else None}
 if db.execute("select 1 from sqlite_master where name='receive_counters'").fetchone():
  report['receive_counters']=[dict(zip(['code','n','last_seen'],row)) for row in db.execute('select code,n,last_seen from receive_counters order by code')]
creds=json.loads((base/'openclaw/credentials/whatsapp/default/creds.json').read_text())
report['identity']={'registered':bool(creds.get('registered')),'has_id':bool(creds.get('me',{}).get('id')),'has_lid':bool(creds.get('me',{}).get('lid')),'has_name':bool(creds.get('me',{}).get('name')),'has_notify':bool(creds.get('me',{}).get('notify'))}
report['services']={name:subprocess.run(['systemctl','is-active','--quiet',name]).returncode==0 for name in ('stacksignal-openclaw','stacksignal-bot','ollama','caddy')}
report['service_state']=subprocess.run(['systemctl','show','stacksignal-openclaw','--property=ActiveState,SubState,Result,ExecMainStatus,NRestarts,ActiveEnterTimestamp,MemoryCurrent'],capture_output=True,text=True,timeout=10).stdout.splitlines()
report['watchdog_timer_active']=subprocess.run(['systemctl','is-active','--quiet','stacksignal-whatsapp-watchdog.timer']).returncode==0
watchdog_log=subprocess.run(['journalctl','-u','stacksignal-whatsapp-watchdog','--since','15 minutes ago','--no-pager','-o','cat','-n','50'],capture_output=True,text=True,timeout=10).stdout
report['watchdog_actions']=re.findall(r'"action": "(healthy|service_grace|connection_grace|clock_changed|owner_action_required|retry_limited|restart)"',watchdog_log)
with sqlite3.connect((base/'deliveries.sqlite').as_uri()+'?mode=ro',uri=True) as db:
 report['delivery_counts']=[dict(zip(['phase','count','oldest_update','newest_update'],row)) for row in db.execute('select phase,count(*),min(updated_at),max(updated_at) from deliveries group by phase')]
 report['uncertain_attempts']=[dict(zip(['attempts','count'],row)) for row in db.execute("select attempts,count(*) from deliveries where phase='uncertain' group by attempts")]
report['disk']=subprocess.run(['df','-P',str(base)],capture_output=True,text=True,timeout=10).stdout.splitlines()[-1].split()[1:5]
failure_log=subprocess.run(['journalctl','-u','stacksignal-openclaw','--since','7 days ago','--no-pager','-o','cat','-n','10000'],capture_output=True,text=True,timeout=20).stdout
codes=['logged out','restart required','connection closed','connection failure','reconnect','401','403','408','428','440','515','ENOSPC','ENOMEM','out of memory','fatal','max retries']
report['failure_counts']={code:failure_log.lower().count(code.lower()) for code in codes}
# Only connection/service diagnostics, never message/decryption lines or bodies.
lines=[line for line in failure_log.splitlines() if any(code in line.lower() for code in ('connection closed','connection failure','reconnect','logged out','channel exited','fatal'))]
safe='\n'.join(lines[-20:])
safe=re.sub(r'https?://[^\s"<>]+','[URL]',safe)
safe=re.sub(r'\b\d{5,}(?:[:@.-][A-Za-z0-9.-]+)*','[IDENTIFIER]',safe)
report['connection_diagnostic']=safe[-5000:]
if request.get('quality_audit') is True:
 # Only checked-in synthetic prompts. No group text, provider keys or chat sends.
 env=dict(line.split('=',1) for line in Path('/etc/stacksignal/bot.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
 try:
  audit=subprocess.run(['runuser','-u','stacksignal','--','env','OLLAMA_MODEL='+env.get('OLLAMA_MODEL','qwen3:4b'),'/opt/node/bin/node','/opt/stacksignal-pairing/bot/deploy/columbus-model-audit.mjs'],capture_output=True,timeout=440)
  if audit.returncode:report['model_audit_error']='Synthetic model audit failed'
  else:report['model_audit']=json.loads(audit.stdout)
 except subprocess.TimeoutExpired:report['model_audit_error']='Synthetic model audit timed out'
script="import {readFileSync} from 'node:fs';import {encryptPrivateResult} from '/opt/stacksignal-pairing/bot/deploy/pair-phone.mjs';const x=JSON.parse(readFileSync(0,'utf8'));console.log(JSON.stringify(encryptPrivateResult(x.result,x.request)));"
result=subprocess.run(['/opt/node/bin/node','--input-type=module','-e',script],input=json.dumps({'request':request,'result':report}).encode(),capture_output=True,timeout=10,check=True)
print(result.stdout.decode().strip())
