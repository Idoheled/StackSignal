import { readBoundedBody, signedHeaders, verifySignature, validateReceipt, validateOpsEvent } from './whatsapp-protocol.ts';
import type { DispatchConfig, RPC } from './whatsapp-dispatch.ts';
export type Stage = { key: string; label: string; status: 'healthy'|'waiting'|'degraded'|'down'|'unknown'; detail: string; last_success?: string|null };
export function assessHealth(s:any, bot:any, website:boolean, now=Date.now()): Stage[] {
 const stale=(x:unknown,ms:number)=>typeof x!=='string'||!Number.isFinite(Date.parse(x))||now-Date.parse(x)>ms;
 const stages:Stage[]=[{key:'database',label:'Database',status:'healthy',detail:'Authenticated database query completed.'}];
 const add=(key:string,label:string,bad:boolean,detail:string,last_success?:string|null,wait=false)=>stages.push({key,label,status:bad?'degraded':wait?'waiting':'healthy',detail,last_success});
 add('discovery','Discovery',Number(s.sources?.overdue)>0||Number(s.sources?.errors)>0,`${Number(s.sources?.active)||0} active watches; ${Number(s.sources?.overdue)||0} overdue checks; ${Number(s.sources?.errors)||0} source errors.`,s.sources?.last_success);
 add('collection','Collection',Number(s.jobs?.stuck)>0||Number(s.jobs?.failed)>0,`${Number(s.jobs?.pending)||0} pending; ${Number(s.jobs?.stuck)||0} overdue; ${Number(s.jobs?.failed)||0} unresolved failed jobs.`);
 if(s.diagnostics_started_at){
  const warming=!stale(s.diagnostics_started_at,20*60000);
  const missing=['collection','evaluation','internal_review'].filter(key=>!s.runs?.some((r:any)=>r.stage===key&&!stale(r.last_success,20*60000)));
  add('scheduler','Scheduled processing',!warming&&missing.length>0,missing.length?`No recent successful run: ${missing.join(', ')}.`:'Collection, evaluation and local review completed within 20 minutes.',null,warming&&missing.length>0);
 }
 const e=s.evaluation||{},expected=['budget_wait','pacing_wait','cooldown','batching_wait','reservation_wait'].includes(e.state);
 const overdueReviews=Number(s.reviews?.overdue)||0,providerConfigError=['configuration_error','missing_key'].includes(e.state)&&s.profile?.gemini_mode!=='off';
 const evalBad=overdueReviews>0||providerConfigError||(s.profile?.gemini_mode!=='off'&&stale(e.coverage?.checked_at,20*60000));
 const providerWait=e.state==='cooldown'?'Gemini is in retry cooldown.':expected?'Gemini is waiting for quota, pacing or batching.':'';
 add('evaluation','Evaluation',evalBad,`${Number(s.reviews?.pending)||0} pending reviews; ${overdueReviews} older than the 25-hour review threshold. ${providerConfigError?'Provider configuration/request validation needs attention. ':''}${providerWait}${overdueReviews?' Overdue reviews require fallback progress.':''}`.trim(),e.last_success,expected||s.profile?.gemini_mode==='off');
 const fallbackStale=stale(e.internal_review?.last_run,20*60000),rejected=Number(e.internal_review?.rejected)||0,deferred=Number(e.internal_review?.deferred)||0;
 add('internal_review','Local review fallback',fallbackStale||rejected>0,fallbackStale?'No successful local review sweep within 20 minutes. Check scheduled run failures.':rejected?`${rejected} invalid review rows isolated; other valid rows can continue.`:deferred?`${deferred} reviews left for later sweeps after the bounded processing limit.`:'Evidence-based fallback is running on its five-minute schedule.',e.internal_review?.last_run,deferred>0);
 const d=s.discovery||{};const dailyBad=(s.profile?.repo_discovery!==false&&stale(d.repository_last_success,30*3600000))||(s.profile?.trending_discovery!==false&&stale(d.trending_daily_success,30*3600000))||(Number(s.profile?.search_monthly_limit)>0&&s.web_discovery?.configured===true&&stale(s.web_discovery?.last_success,30*3600000));
 add('daily_discovery','Daily discovery',dailyBad,'Daily GitHub, Trending and configured web discovery windows.',d.repository_last_success);
 const n=s.notifications||{};
 add('dispatch','New-link delivery',Boolean(n.enabled)&&(Number(n.stuck)>0||Number(n.uncertain)>0||Number(n.admission_gaps)>0||Number(bot?.deliveries?.uncertain)>0||Number(bot?.deliveries?.stuck)>0),`${Number(n.sent)||0} confirmed; ${Number(n.pending)||0} pending; ${Math.max(Number(n.uncertain)||0,Number(bot?.deliveries?.uncertain)||0)} uncertain; ${Number(n.admission_gaps)||0} missing eligible events.`,null,!n.enabled);
 stages.push({key:'website',label:'Platform website',status:website?'healthy':'down',detail:website?'Configured public application responded.':'Platform status endpoint did not pass its check.'});
 const heartbeatOK=bot?.connected===true&&Number.isSafeInteger(bot?.heartbeat_at)&&now-bot.heartbeat_at>=-5000&&now-bot.heartbeat_at<=120000;
 const session=bot?.session;
 const activityOK=!session||(session.activity_error===0&&Number.isSafeInteger(session.activity_at)&&now-session.activity_at>=-5000&&now-session.activity_at<=86400000);
 const receiveOK=!session||!('receive_ready' in session)||session.receive_ready===1;
 const connected=heartbeatOK&&activityOK&&receiveOK;
 const detail=!heartbeatOK?'Receiver or paired group listener is unavailable/stale.':!activityOK?'WhatsApp session activity is failed or stale.':!receiveOK?'WhatsApp is connected but its incoming queue is not ready.':session?'Paired listener, acknowledged activity and incoming delivery are ready.':'Paired group listener has a fresh connected heartbeat.';
 stages.push({key:'whatsapp',label:'WhatsApp connection',status:connected?'healthy':'down',detail});
 stages.push({key:'ollama',label:'Local LLM',status:bot?.ollama_ok===true?'healthy':'down',detail:bot?.ollama_ok===true?'Local Ollama HTTP service responded.':'Local Ollama service did not respond.'});
 add('questions','Columbus questions',Number(bot?.questions?.failed_1h)>=3||Number(bot?.questions?.uncertain)>0||Number(bot?.questions?.stuck)>0,`${Number(bot?.questions?.answered_24h)||0} answered in 24h; ${Number(bot?.questions?.failed_1h)||0} recent generation failures; ${Number(bot?.questions?.stuck)||0} stuck questions.`);
 return stages;
}
export async function monitorOperations(config:DispatchConfig,rpc:RPC,send:typeof fetch=fetch) {
 const base=new URL(config.webhookURL).origin;
 const probes=await Promise.allSettled([
  (async()=>{const body='{"operation":"status"}';const r=await send(base+'/v1/status',{method:'POST',redirect:'error',signal:AbortSignal.timeout(8000),headers:{'content-type':'application/json',...await signedHeaders(config.secret,'ops-status',body)},body});const text=await readBoundedBody(r,12000);if(!r.ok||!await verifySignature(config.secret,'ops-receipt',text,r.headers))throw Error('Unverified bot status');return JSON.parse(text);})(),
  (async()=>{const r=await send(config.appOrigin+'/api/status',{redirect:'error',signal:AbortSignal.timeout(8000),headers:{'User-Agent':'Mozilla/5.0 StackSignal-CI'}});const s=JSON.parse(await readBoundedBody(r,4096));return r.ok&&s.configured===true;})(),
 ]);
 const bot=probes[0].status==='fulfilled'?probes[0].value:null, website=probes[1].status==='fulfilled'&&probes[1].value===true;
 const reconciled=await rpc('ss_ops_reconcile_snapshot',{}) as any;
 if(reconciled?.ok!==true||!reconciled.snapshot)throw Error('Health snapshot unavailable');
 const snapshot=reconciled.snapshot;
 const stages=assessHealth(snapshot,bot,website);
 const claimed=await rpc('ss_ops_observe_claim',{observation:{...snapshot,bot,stages},conditions:stages.filter(x=>['degraded','down'].includes(x.status)).map(x=>({code:x.key+'_degraded',severity:x.status==='down'?'critical':'warning',summary:x.label+': '+x.detail})),batch_size:3}) as any;
 if(claimed?.ok!==true||!Array.isArray(claimed.events))throw Error('Health incident claim unavailable');
 const events=claimed.events as any[];
 const counts={queued:0,sent:0,uncertain:0,retry:0};
 for(const e of events){let outcome:keyof typeof counts='retry',message_id:string|null=null;
  try {const event=validateOpsEvent({id:e.id,payload:e.payload},config.appOrigin),body=JSON.stringify(event);const r=await send(base+'/v1/ops',{method:'POST',redirect:'error',signal:AbortSignal.timeout(8000),headers:{'content-type':'application/json',...await signedHeaders(config.secret,'ops-event',body)},body});const text=await readBoundedBody(r,2048);if(![200,202,409].includes(r.status)||!await verifySignature(config.secret,'receipt',text,r.headers))throw Error('No signed health receipt');const receipt=validateReceipt(JSON.parse(text),e.id);if(r.status===409&&receipt.status!=='uncertain')throw Error('Invalid health receipt');outcome=receipt.status;message_id=receipt.message_id||null;}catch{/* Retry the same durable event ID only. */}
  if(await rpc('ss_ops_finish_event',{event_id:e.id,expected_lease:e.lease_id,outcome,message_id})===true)counts[outcome]++;
 }
 return {ok:true,...counts,checked_at:snapshot.checked_at};
}
