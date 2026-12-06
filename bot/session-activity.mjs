import {setTimeout as delay} from 'node:timers/promises';

// WhatsApp connection pings and "unavailable" presence do not establish that
// its linked-device UI recorded activity. Use the normal client presence API,
// briefly, without messages, history sync, directory reads, or permanent online.
export async function refreshSessionActivity(sock,{wait=delay,timeoutMs=15000}={}){
 if(typeof sock.sendPresenceUpdate!=='function'||!sock.user?.name)throw Error('Session activity API unavailable');
 let timer;
 const refresh=(async()=>{
  try{await sock.sendPresenceUpdate('available');await wait(1000);}
  finally{await sock.sendPresenceUpdate('unavailable');}
 })();
 try{await Promise.race([refresh,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Session activity timeout')),timeoutMs);})]);}
 finally{clearTimeout(timer);}
}
