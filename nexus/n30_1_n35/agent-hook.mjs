// Server-side host hook. Never takes a project/root from request content.
import {NexusClient} from '../n21_n30/sdk.mjs';
const roles=new Set(['chat','specialist','swarm']);
export async function nexusVerifiedTask(q,row,role='chat',env=process.env){
 if(env.NEXUS_RUNTIME_ENABLED!=='1'||!env.NEXUS_STATE_ROOT||q.externalProject!==undefined||q.recordExperience!==true||!roles.has(role))return null;
 // N21 SDK runs independently and validates before returning its receipt.
 const client=new NexusClient({root:env.NEXUS_STATE_ROOT,project:'neuralmesh',python:env.NEXUS_PYTHON||'python3'});
 const p=await client.execute(row,{role,backend:'local'});
 if(p?.data?.source!=='neuralmesh'||p.data.row.id!==row.id||p.data.receipt.status!=='done')throw Error('Nexus receipt mismatch');
 return p;
}
export async function nexusAddition(q,expected,role='chat',env=process.env){
 // Restrict to two bounded integer addends. Existing deterministic answer remains authoritative.
 const m=q.message?.match(/^\s*(?:please\s+)?(?:(?:calculate|compute|what is|evaluate|solve)\s+)?([+-]?\d{1,10})\s*(?:\+|plus)\s*([+-]?\d{1,10})\s*[?!.]?\s*$/i);
 if(!m||!/^[-+]?\d+$/.test(expected))return null;
 const values=[Number(m[1]),Number(m[2])],row={id:q.id+'-nexus-add',kind:'arithmetic',description:'sum integers',payload:{values}};
 try{
  const p=await nexusVerifiedTask(q,row,role,env);
  if(!p)return null;
  if(String(p.data.receipt.result.sum)!==expected)throw Error('independent sum disagreement');
  return {verified:true,sha256:p.sha256,kind:'arithmetic'};
 }catch{return {verified:false,reason:'nexus-unavailable-or-disagrees'};}
}
