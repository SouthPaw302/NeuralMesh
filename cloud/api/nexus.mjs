// Owner-only read-only status endpoint. Default disabled, independent of chat.
// Does not expose remote keys, paths, job commands, research artifacts or prompts.
import {auth} from '../lib/protocol.mjs';
import {configuredNexus} from '../lib/nexus-client.mjs';
const send=(res,status,data)=>res.status(status).json(data);
const hex=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
const label=s=>typeof s==='string'&&/^[a-zA-Z0-9_-]{1,64}$/.test(s);
const count=n=>Number.isSafeInteger(n)&&n>=0;
export function validateResearch(x){
 if(!x||x.schema!=='NEXUS/RESEARCH-STATUS/1'||!label(x.project)||!count(x.model_count)||!Array.isArray(x.models)||x.models.length>20||x.models.length>x.model_count||typeof x.truncated!=='boolean'||x.training_enabled_via_gateway!==false||x.openai_enabled!==false)throw Error('Invalid research status');
 if(!x.jobs||Object.keys(x.jobs).some(k=>!['queued','running','done','failed'].includes(k)||!count(x.jobs[k])))throw Error('Invalid research job counts');
 const models=x.models.map(m=>{if(!hex(m.anchor)||!label(m.source)||!label(m.backend)||typeof m.integrity!=='boolean'||m.activation!=='review-only')throw Error('Invalid model record');return {anchor:m.anchor,source:m.source,backend:m.backend,integrity:m.integrity,activation:m.activation}});
 return {project:x.project,jobs:x.jobs,model_count:x.model_count,models,truncated:x.truncated,training_enabled_via_gateway:false,openai_enabled:false};
}
export async function handleNexus(req,res,env=process.env,factory=configuredNexus){
 res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');
 const password=env.NEURALMESH_ACCESS_TOKEN;
 if(!password||password.length<24)return send(res,503,{error:'Owner access is not configured'});
 if(!auth(req.headers.authorization,password))return send(res,401,{error:'Access denied'});
 if(req.method!=='GET'){res.setHeader('Allow','GET');return send(res,405,{error:'Method not allowed'});}
 if(env.NEXUS_REMOTE_ENABLED!=='1')return send(res,200,{state:'disabled'});
 try{const client=factory('chat',env);return send(res,200,{state:'connected',research:validateResearch(await client.call('research-status',{}))});}
 catch{return send(res,503,{state:'unavailable',error:'Nexus host unavailable or research status not authorized'});}
}
export default handleNexus;
