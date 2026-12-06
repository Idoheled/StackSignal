// One owner-authorized operational notice checks the real gateway echo path.
// It deliberately matches the question prefix. It MUST NOT become a question.
import {readFileSync,writeFileSync,existsSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {setTimeout as delay} from 'node:timers/promises';
import {sendWhatsApp} from '/opt/stacksignal/bot/transport.mjs';
import {requireGroup} from '/opt/stacksignal/bot/columbus-policy.mjs';
process.umask(0o077);
const request=JSON.parse(readFileSync(0,'utf8')),target=requireGroup(request.destination.group_jid);
if(!request.destination.group_verified||request.destination.group_name!=='StackSignal'||!/^[a-f0-9]{40}$/.test(request.sha))throw Error('Verified release request required');
const path='/var/lib/stacksignal-bot/activation/echo-'+request.sha+'.json';
let report;
if(existsSync(path)){
 report=JSON.parse(readFileSync(path,'utf8'));
 if(report.status==='sent'&&report.echo_suppressed===true){console.log(JSON.stringify(report));process.exit(0);}
 // A confirmed send may resume read-only verification. An ambiguous send never retries.
 if(report.status!=='sent_to_group'||!report.message_id)throw Error('Prior verification requires reconciliation');
}else{
 report={status:'sending',echo_suppressed:false,started_at:new Date().toISOString()};
 writeFileSync(path,JSON.stringify(report),{mode:0o600,flag:'wx'});
 const id=await sendWhatsApp('Columbus — automated recovery verification. This operational notice checks that bot messages do not trigger question replies.',{target,executable:'/opt/node/bin/openclaw'});
 report={...report,status:'sent_to_group',message_id:id};writeFileSync(path,JSON.stringify(report));
}
for(let attempt=0;attempt<20;attempt++){
 const db=new DatabaseSync('/var/lib/stacksignal-bot/columbus.sqlite',{readOnly:true});let own,question;
 try{
  own=db.prepare('select echo_at from outbound_messages where id=?').get(report.message_id);
  question=db.prepare('select status from questions where id=?').get(report.message_id);
 }finally{db.close();}
 if(question)throw Error('Operational notice became a question');
 if(own?.echo_at){
  report={...report,status:'sent',echo_suppressed:true,verified_at:new Date().toISOString()};
  writeFileSync(path,JSON.stringify(report));console.log(JSON.stringify(report));process.exit(0);
 }
 await delay(1000);
}
throw Error('Outbound echo was not observed');
