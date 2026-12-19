// Stateless project inference. The caller cannot request owner memory or learning.
import {createHash,createHmac,timingSafeEqual} from 'node:crypto';
import {isBrainRequest} from './brain-intent.mjs';
export const version=1;
export const projectId=s=>typeof s==='string'&&/^[a-z][a-z0-9-]{1,47}$/.test(s);
export const requestId=s=>typeof s==='string'&&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(s);
export const projectModes=['auto','generation','sentiment','entities','translation','math','coding','reasoning','embedding'];
export function projectConfig(raw){
 if(!raw)return null;
 const map=JSON.parse(raw);
 if(!map||typeof map!=='object'||Array.isArray(map))throw Error('Invalid project configuration');
 const entries=Object.entries(map);
 if(entries.length>64||entries.some(([name,digest])=>!projectId(name)||typeof digest!=='string'||!/^[a-f0-9]{64}$/.test(digest))||new Set(entries.map(([,d])=>d)).size!==entries.length)throw Error('Invalid project configuration');
 return new Map(entries);
}
const projectKeyPrefix='NEURALMESH_PROJECT_KEY_';
const standaloneProjectName=key=>{
 if(!key.startsWith(projectKeyPrefix))return null;
 const suffix=key.slice(projectKeyPrefix.length);
 if(!/^[A-Z][A-Z0-9_]{1,47}$/.test(suffix))return null;
 return suffix.toLowerCase().replaceAll('_','-');
};
// Legacy entries retain precedence. A bad or duplicate standalone entry does
// not disable other projects, and no variable is ever updated by this code.
export function projectConfigForCaller(env,name){
 const legacy=projectConfig(env.NEURALMESH_PROJECT_KEYS)??new Map();
 if(legacy.has(name))return legacy;
 const keys=Object.keys(env).filter(key=>standaloneProjectName(key)!==null);
 if(!projectId(name))return legacy.size||keys.length?legacy:null;
 const key=projectKeyPrefix+name.toUpperCase().replaceAll('-','_');
 if(!Object.hasOwn(env,key))return legacy.size||keys.length?legacy:null;
 const digest=env[key];
 if(typeof digest!=='string'||!/^[a-f0-9]{64}$/.test(digest)
    ||Array.from(legacy.values()).includes(digest)||keys.some(other=>other!==key&&env[other]===digest)){
  throw Error('Invalid standalone project configuration');
 }
 return new Map([[name,digest]]);
}
export function authorizeProject(config,name,authorization){
 if(!projectId(name)||typeof authorization!=='string'||!/^Bearer [A-Za-z0-9_-]{32,256}$/.test(authorization))return false;
 const digest=config.get(name);
 return !!digest&&timingSafeEqual(createHash('sha256').update(authorization.slice(7)).digest(),Buffer.from(digest,'hex'));
}
export function scopedId(project,id,secret){
 if(!projectId(project)||!requestId(id)||!Buffer.isBuffer(secret)||secret.length!==32)throw Error('Invalid scope');
 const b=createHmac('sha256',secret).update('neuralmesh-project-v1:'+project+':'+id.toLowerCase()).digest().subarray(0,16);
 b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128;
 const h=b.toString('hex');return [h.slice(0,8),h.slice(8,12),h.slice(12,16),h.slice(16,20),h.slice(20)].join('-');
}
export function validateProjectTask(q){
 if(!projectId(q.externalProject)||!projectModes.includes(q.mode)||q.recordExperience!==false||!Array.isArray(q.memory)||q.memory.length||!Array.isArray(q.feedback)||q.feedback.length||typeof q.message!=='string'||isBrainRequest(q)||/^\s*(?:remember|retain|store|save|recall|what (?:do you remember|did i tell you|have i told you))\b/i.test(q.message))throw Error('Project request is not stateless inference');
 return q;
}
export function projectTask(project,body){
 if(!body||typeof body!=='object'||Array.isArray(body)||body.version!==version||!requestId(body.id)||Object.keys(body).some(k=>!['version','id','message','mode','context','history'].includes(k))||typeof body.message!=='string')throw Error('Invalid project request');
 const history=body.history??[];
 if(!Array.isArray(history)||history.some(x=>!x||Object.keys(x).some(k=>!['role','content'].includes(k))))throw Error('Invalid history');
 return validateProjectTask({externalProject:project,mode:body.mode??'auto',message:body.message,context:body.context??'',history,memory:[],feedback:[],recordExperience:false});
}
