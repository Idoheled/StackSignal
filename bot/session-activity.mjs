import {setTimeout as delay} from 'node:timers/promises';

// The pinned socket emits connection=open even if its initial passive/active IQ
// fails. Require a fresh server acknowledgement, not only a local heartbeat.
const iq=(xmlns,tag,type)=>({tag:'iq',attrs:{to:'s.whatsapp.net',xmlns,type},content:[{tag,attrs:{}}]});
export async function refreshSessionActivity(sock,{wait=delay,timeoutMs=15000}={}){
 if(typeof sock.query!=='function'||typeof sock.sendNode!=='function'||typeof sock.sendPresenceUpdate!=='function')throw Error('Session activity API unavailable');
 const acknowledge=async node=>{
  const result=await sock.query(node,5000);
  if(result?.tag!=='iq'||result.attrs?.type!=='result')throw Error('Session activity acknowledgement required');
 };
 const presence=async type=>{
  if(sock.user?.name)return sock.sendPresenceUpdate(type);
  // The vendor convenience method skips unnamed sessions. Send only the fixed
  // presence type; never invent a push name or change the account profile.
  await sock.sendNode({tag:'presence',attrs:{type}});
  sock.ev?.emit('connection.update',{isOnline:type==='available'});
  if(type==='available'&&typeof sock.sendUnifiedSession==='function')void Promise.resolve(sock.sendUnifiedSession()).catch(()=>{});
 };
 let timer;
 const refresh=(async()=>{
  await acknowledge(iq('passive','active','set'));
  try{await presence('available');await wait(1000);}
  finally{await presence('unavailable');}
  await acknowledge(iq('w:p','ping','get'));
 })();
 try{await Promise.race([refresh,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Session activity timeout')),timeoutMs);})]);}
 finally{clearTimeout(timer);}
}
