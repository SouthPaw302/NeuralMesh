// Additive auth-only client. No process spawn, model weights, sandbox or caller URL.
import {createHmac,randomBytes} from 'node:crypto';
const roles=new Set(['chat','specialist','swarm']);
const MAX=128000;
// Python I21 canonical encoding: restricted to strings, booleans, null and safe integers.
function canonical(v){
 if(v===null||typeof v==='boolean'||typeof v==='string')return JSON.stringify(v);
 if(typeof v==='number'&&Number.isSafeInteger(v))return JSON.stringify(v===0?0:v);
 if(Array.isArray(v))return '['+v.map(canonical).join(',')+']';
 if(v&&Object.getPrototypeOf(v)===Object.prototype){
  const keys=Object.keys(v).sort();
  if(keys.some(k=>!/^[a-zA-Z0-9_-]+$/.test(k)))throw Error('Unsupported key');
  return '{'+keys.map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}';
 }
 throw Error('Unsupported Nexus value');
}
const repoPattern=/^[a-z0-9_.-]{1,100}\/[a-z0-9_.-]{1,100}$/;
export class NexusRemoteClient{
 constructor({endpoint,principal,key,repo,role,timeout=2500,loopbackTest=false}){
  const url=new URL(endpoint);
  const local=loopbackTest&&url.protocol==='http:'&&url.hostname==='127.0.0.1';
  if(!(url.protocol==='https:'||local)||url.username||url.password||url.search||url.hash||url.pathname!=='/v1/operation')throw Error('Invalid Nexus endpoint');
  if(!/^[a-z][a-z0-9-]{0,62}$/.test(principal)||!/^([a-f0-9]{2}){32,64}$/.test(key)||!repoPattern.test(repo)||repo.split('/').some(x=>x==='.'||x==='..')||!roles.has(role)||!Number.isInteger(timeout)||timeout<1||timeout>10000)throw Error('Invalid Nexus configuration');
  this.endpoint=url.href;this.principal=principal;this.key=Buffer.from(key,'hex');this.repo=repo;this.role=role;this.timeout=timeout;
 }
 async call(op,args){
  if(!/^[a-z][a-z-]{0,63}$/.test(op))throw Error('Invalid operation');
  const now=Math.floor(Date.now()/1000),nonce=randomBytes(16).toString('hex');
  const body={v:1,principal:this.principal,nonce,issued:now,expires:now+60,repo:this.repo,role:this.role,op,args};
  const raw=JSON.stringify({body,mac:createHmac('sha256',this.key).update(canonical(body)).digest('hex')});
  if(Buffer.byteLength(raw)>MAX)throw Error('Nexus request too large');
  const res=await fetch(this.endpoint,{method:'POST',headers:{'content-type':'application/json'},body:raw,redirect:'error',signal:AbortSignal.timeout(this.timeout)});
  if(!res.ok||!res.body)throw Error('Nexus unavailable or rejected');
  let count=0;const chunks=[];const reader=res.body.getReader();
  try{while(true){const {done,value}=await reader.read();if(done)break;count+=value.byteLength;if(count>MAX)throw Error('Nexus response too large');chunks.push(Buffer.from(value));}}finally{await reader.cancel().catch(()=>{});}
  const reply=JSON.parse(Buffer.concat(chunks).toString('utf8'));
  if(reply.request!==nonce||reply.repo!==this.repo||reply.op!==op||!Object.hasOwn(reply,'result'))throw Error('Nexus response scope mismatch');
  return reply.result;
 }
}
export function configuredNexus(role,env=process.env){
 if(env.NEXUS_REMOTE_ENABLED!=='1'||!roles.has(role))return null;
 const suffix=role.toUpperCase();
 return new NexusRemoteClient({endpoint:env.NEXUS_REMOTE_ENDPOINT,principal:env['NEXUS_REMOTE_PRINCIPAL_'+suffix],key:env['NEXUS_REMOTE_KEY_'+suffix],repo:'southpaw302/neuralmesh',role});
}
export async function nexusAddition(q,expected,role='chat',env=process.env,clientFactory=configuredNexus){
 if(env.NEXUS_REMOTE_ENABLED!=='1'||q.externalProject!==undefined||q.recordExperience!==true||!roles.has(role))return null;
 const m=q.message?.match(/^\s*(?:please\s+)?(?:(?:calculate|compute|what is|evaluate|solve)\s+)?([+-]?\d{1,10})\s*(?:\+|plus)\s*([+-]?\d{1,10})\s*[?!.]?\s*$/i);
 if(!m||!/^[-+]?\d+$/.test(expected)||typeof q.id!=='string'||!/^[0-9a-f-]{36}$/i.test(q.id))return null;
 const values=[Number(m[1]),Number(m[2])];
 try{
  const receipt=await clientFactory(role,env).call('verified-addition',{id:q.id+'-nexus-add',values});
  if(String(receipt.sum)!==expected||! /^[a-f0-9]{64}$/.test(receipt.sha256))throw Error('Nexus receipt mismatch');
  return {verified:true,sha256:receipt.sha256,kind:'arithmetic'};
 }catch{return {verified:false,reason:'nexus-unavailable-or-disagrees'};}
}

