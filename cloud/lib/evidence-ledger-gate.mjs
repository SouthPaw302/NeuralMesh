/** Exact typed-source adjudication, not fact certification or authorization.
 * Source registry is a caller-independent integrity boundary; no LLM fallback for typed jobs.
 * Node standard crypto Ed25519, half-open UTC seconds. No network or mutable state.
 */
import crypto from 'node:crypto';
const VERSION='NM/ELG/1',MAX_EPOCH=4102444800,MAX_RECORDS=128,MAX_WIRE=256_000;
const keys=['schema','record_id','source_id','subject','predicate','unit','valid_from','valid_to','value'];
const schemas={count:'count',available:'bool',status:'enum'};
const idPattern=/^[A-Za-z0-9_.:-]{1,64}$/;const hex64=/^[0-9a-f]{64}$/;const hex128=/^[0-9a-f]{128}$/;const spki=Buffer.from('302a300506032b6570032100','hex');
const plain=v=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&(Object.getPrototypeOf(v)===Object.prototype||Object.getPrototypeOf(v)===null);
const exact=(v,names)=>plain(v)&&Object.keys(v).length===names.length&&names.every(k=>Object.hasOwn(v,k));
const validId=v=>typeof v==='string'&&idPattern.test(v);const timestamp=v=>Number.isSafeInteger(v)&&v>=0&&v<=MAX_EPOCH;
class Reject extends Error{};const need=(v,r)=>{if(!v)throw new Reject(r)};
// Recursive canonical sort. Typed schema admits ASCII IDs/enums, integer values, booleans only.
export function canonical(v){if(plain(v))return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}';if(Array.isArray(v))return '['+v.map(canonical).join(',')+']';return JSON.stringify(v);}
export const digest=v=>crypto.createHash('sha256').update(canonical(v),'ascii').digest('hex');
function valueOk(p,v){return p==='count'?Number.isSafeInteger(v)&&v>=-1e9&&v<=1e9:p==='available'?typeof v==='boolean':p==='status'&&typeof v==='string'&&['ready','offline','waiting'].includes(v);}
const res=(answer,reason,evidence=[])=>({route:answer==='fallback'?'model':'local',answer,reason,evidence:[...evidence].sort(),authority:answer==='fallback'?'provisional_only':'bounded_evidence_result'});
function validRegistry(registry,pin){need(typeof pin==='string'&&hex64.test(pin)&&plain(registry)&&Object.keys(registry).length<=64&&Object.entries(registry).every(([k,v])=>validId(k)&&exact(v,['public_key','revoked'])&&typeof v.public_key==='string'&&hex64.test(v.public_key)&&typeof v.revoked==='boolean'),'registry_schema');need(digest(registry)===pin,'registry_pin');}
export function routeEvidence(task,registry,pin,{trustedMode}={}){
 try{
  need(['typed','prose'].includes(trustedMode),'unknown_mode');
  if(trustedMode==='prose'){
   need(exact(task,['id','kind','claim','sources'])&&task.kind==='semantic','prose_contract');need(validId(task.id)&&typeof task.claim==='string'&&task.claim.length>0&&task.claim.length<=2048,'prose_claim');need(plain(task.sources)&&Object.keys(task.sources).length>0&&Object.keys(task.sources).length<=32&&Object.entries(task.sources).every(([k,v])=>validId(k)&&typeof v==='string'&&v.length<=4096),'prose_sources');return res('fallback','genuinely_unstructured');
  }
  need(exact(task,['id','kind','subject','predicate','unit','as_of','expected','records'])&&task.kind==='typed_evidence','typed_contract');const q=task;need(validId(q.id)&&validId(q.subject)&&typeof q.predicate==='string'&&Object.hasOwn(schemas,q.predicate)&&q.unit===schemas[q.predicate]&&timestamp(q.as_of)&&valueOk(q.predicate,q.expected),'typed_query');validRegistry(registry,pin);need(Array.isArray(q.records)&&q.records.length<=MAX_RECORDS,'record_bound');
  const seen=new Map(),matches=[];
  for(const envelope of q.records){need(exact(envelope,['body','signature']),'envelope_schema');const {body:b,signature:sig}=envelope;need(exact(b,keys)&&b.schema===VERSION&&['record_id','source_id','subject','predicate'].every(k=>validId(b[k])),'body_schema');need(Object.hasOwn(schemas,b.predicate)&&b.unit===schemas[b.predicate]&&valueOk(b.predicate,b.value),'strict_value_type_unit');need(timestamp(b.valid_from)&&timestamp(b.valid_to)&&b.valid_from<b.valid_to,'interval');need(typeof sig==='string'&&hex128.test(sig),'signature_encoding');const source=Object.hasOwn(registry,b.source_id)?registry[b.source_id]:null;need(source&&!source.revoked,'source_invalid_or_revoked');let valid=false;try{const key=crypto.createPublicKey({key:Buffer.concat([spki,Buffer.from(source.public_key,'hex')]),format:'der',type:'spki'});valid=crypto.verify(null,Buffer.from(canonical(b),'ascii'),key,Buffer.from(sig,'hex'));}catch{}need(valid,'signature_invalid');const hash=digest(envelope);need(!seen.has(b.record_id)||seen.get(b.record_id)===hash,'equivocation');if(seen.has(b.record_id))continue;seen.set(b.record_id,hash);if(b.subject===q.subject&&b.predicate===q.predicate&&b.unit===q.unit&&b.valid_from<=q.as_of&&q.as_of<b.valid_to)matches.push(b);}
  if(!matches.length)return res('insufficient','no_current_scoped_evidence');const vals=new Set(matches.map(b=>canonical(b.value)));if(vals.size!==1)return res('insufficient','conflicting_current_evidence',matches.map(b=>b.record_id));return res(matches[0].value===q.expected?'supported':'contradicted','exact_current_authenticated_assertion',matches.map(b=>b.record_id));
 }catch(e){return res('rejected',e instanceof Reject?e.message:'malformed_input');}
}
export function provisionalAnswer(route,answer,sourceIds){need(canonical(route)===canonical(res('fallback','genuinely_unstructured')),'not_prose_fallback');need(exact(answer,['answer','evidence'])&&['supported','contradicted','insufficient'].includes(answer.answer)&&Array.isArray(answer.evidence)&&sourceIds instanceof Set&&answer.evidence.every(x=>validId(x)&&sourceIds.has(x))&&new Set(answer.evidence).size===answer.evidence.length&&(answer.answer==='insufficient'||answer.evidence.length>0),'model_output_shape');return {authority:'provisional_only',answer:answer.answer,evidence:[...answer.evidence]};}
const wireOk=v=>{try{return Buffer.byteLength(JSON.stringify(v))<=MAX_WIRE;}catch{return false;}};
export function looksTyped(body){return plain(body)&&(body.kind==='typed_evidence'||['records','predicate','as_of','expected'].some(k=>Object.hasOwn(body,k)));}
export function verifiedRequest(body,env=process.env,now=Math.floor(Date.now()/1000)){
 if(!wireOk(body))return {http:413,body:{error:'Evidence request exceeds limit',answer:'rejected',modelCalls:0,runnerDispatches:0}};
 // Registry and full config pin are DEPLOYMENT controlled. A caller cannot pin itself.
 const raw=env.NEURALMESH_EVIDENCE_TRUST,expected=env.NEURALMESH_EVIDENCE_TRUST_SHA256;
 let cfg;try{need(typeof raw==='string'&&raw.length<=20_000&&typeof expected==='string'&&hex64.test(expected),'trust_not_configured');cfg=JSON.parse(raw);need(exact(cfg,['schema','registry','expires_at'])&&cfg.schema==='NM/ELG/TRUST/1'&&timestamp(cfg.expires_at)&&cfg.expires_at>now&&cfg.expires_at<=now+90*86400&&digest(cfg)===expected,'trust_invalid_or_expired');validRegistry(cfg.registry,digest(cfg.registry));}catch{return {http:503,body:{error:'Evidence trust registry is unavailable, invalid or expired',answer:'rejected',modelCalls:0,runnerDispatches:0}};}
 const answer=routeEvidence(body,cfg.registry,digest(cfg.registry),{trustedMode:'typed'});return {http:answer.answer==='rejected'?422:200,body:{schema:'NM/ELG/RESULT/1',...answer,modelCalls:0,runnerDispatches:0}};
}
export function runSyntheticGateCheck(){
 const {privateKey,publicKey}=crypto.generateKeyPairSync('ed25519'),registry={lab:{public_key:publicKey.export({format:'der',type:'spki'}).subarray(-32).toString('hex'),revoked:false}},pin=digest(registry);const now=Math.floor(Date.now()/1000);const b={schema:VERSION,record_id:'synthetic-r1',source_id:'lab',subject:'synthetic-device',predicate:'count',unit:'count',valid_from:now-10,valid_to:now+10,value:7};const envelope=body=>({body,signature:crypto.sign(null,Buffer.from(canonical(body),'ascii'),privateKey).toString('hex')});const q={id:'synthetic-q',kind:'typed_evidence',subject:b.subject,predicate:b.predicate,unit:b.unit,as_of:now,expected:7,records:[envelope(b)]};const changed=structuredClone(q);changed.records[0].body.value=8;const conflict=structuredClone(q);conflict.records.push(envelope({...b,record_id:'synthetic-r2',value:8}));const list=[['signed match',q,'supported'],['tampered signature binding',changed,'rejected'],['expired',{...q,as_of:now+10},'insufficient'],['conflict',conflict,'insufficient'],['exact duplicate',{...q,records:[q.records[0],q.records[0]]},'supported'],['invalid contract',{...q,kind:'semantic'},'rejected']];const checks=list.map(([name,task,expected])=>{const got=routeEvidence(task,registry,pin,{trustedMode:'typed'});return {name,pass:got.answer===expected&&got.route==='local'};});return {schema:'NM/ELG/SELFTEST/1',scope:'disposable synthetic key, not owner trust',checks,passed:checks.filter(x=>x.pass).length,total:checks.length,modelCalls:0,runnerDispatches:0};
}
