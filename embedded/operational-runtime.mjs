import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {DatabaseSync} from 'node:sqlite';
import {lock,train,roles,loadModel,encode,centroid,rank,validateNative,canonical,digest,unit} from './cognitive-router.mjs';
import {validate,append,hash,wrap,unwrap} from './experiential-memory.mjs';
import {expandedRoles,expandedLock,expandedInput,expandedDigest,expandedCanonical,expandedStatus,validateExpanded,loadExpanded,inferExpanded} from './expanded-specialists.mjs';
const exec=promisify(execFile);
const CAP=20, MAX_ATTEMPTS=2, LEASE_MS=15*60*1000;
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const fail=(status,message)=>Object.assign(new Error(message),{status});
const require=(ok,status,msg)=>{if(!ok)throw fail(status,msg);};
const clean=(x,n)=>typeof x==='string'&&x.trim().length>0&&x.length<=n;
function imageBytes(v){
 require(v&&['image/png','image/jpeg'].includes(v.mime)&&typeof v.base64==='string'&&v.base64.length<=700000,400,'invalid image');
 const b=Buffer.from(v.base64,'base64');
 require(b.length>0&&b.length<=512000&&b.toString('base64')===v.base64,400,'invalid image encoding');
 const png=b.length>=24&&b.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]));
 const jpeg=b.length>3&&b[0]===255&&b[1]===216&&b[2]===255;
 require(v.mime==='image/png'?png:jpeg,400,'image signature mismatch');
 if(png)require(b.readUInt32BE(16)>0&&b.readUInt32BE(20)>0&&b.readUInt32BE(16)*b.readUInt32BE(20)<=4000000,400,'image dimensions exceed limit');
 return b;
}
export function taskInput(t){
 require(t&&typeof t.id==='string'&&/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$/.test(t.id),400,'invalid task id');
 require(Array.isArray(t.clauses)&&t.clauses.length>=1&&t.clauses.length<=4,400,'invalid clause count');
 const clauses=t.clauses.map(q=>{
  require(q&&typeof q==='object',400,'invalid clause');
  if(Object.hasOwn(q,'specialist')){require(!Object.hasOwn(q,'recall'),400,'conflicting specialist and recall');if(expandedRoles.includes(q.specialist))return expandedInput(q);require(roles.includes(q.specialist),400,'unknown specialist');const {specialist,...rest}=q;require((specialist==='vision')===Object.hasOwn(rest,'image'),400,'specialist modality mismatch');return {...taskInput({id:t.id,clauses:[rest]}).clauses[0],specialist};}
  if(Object.hasOwn(q,'recall')){require([...roles,...expandedRoles].includes(q.recall)&&clean(q.query,1000),400,'invalid recall');return {recall:q.recall,query:q.query};}
  require(clean(q.instruction,500),400,'invalid instruction');
  require(Object.hasOwn(q,'text')!==Object.hasOwn(q,'image'),400,'supply exactly one input');
  if(Object.hasOwn(q,'image')){imageBytes(q.image);return {instruction:q.instruction,image:{mime:q.image.mime,base64:q.image.base64}};}
  require(clean(q.text,2000),400,'invalid text');return {instruction:q.instruction,text:q.text};
 });
 const out={id:t.id,clauses};require(JSON.stringify(out).length<=1500000,400,'task too large');return out;
}
const read=async f=>JSON.parse(await fs.readFile(f,'utf8'));
const save=async(f,p)=>{await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p)+'\n');};
const taskText=t=>t.clauses.map(q=>q.instruction??q.query).join('; ');
export function validateState(s){
 assert.equal(s.schema,'neuralmesh-runtime-state-v1');validate(s.memory);assert(Array.isArray(s.jobs));
 const ids=new Set();
 for(const j of s.jobs){assert.deepEqual(taskInput(j.task),j.task);assert(!ids.has(j.task.id));ids.add(j.task.id);
 assert(['pending','leased','completed','failed'].includes(j.status));assert(Number.isInteger(j.deliveries)&&j.deliveries>=0&&j.deliveries<=MAX_ATTEMPTS);
 if(j.status==='leased'){assert(typeof j.token==='string'&&Number.isFinite(j.expires)&&/^[a-f0-9]{64}$/.test(j.prior_root));}
 if(j.status==='completed'){const rec=s.memory.records.find(r=>r.content.id==='runtime:'+j.task.id);assert(rec);assert.equal(rec.content.receipt.sha256,j.receipt_sha);}
 else assert(!s.memory.records.some(r=>r.content.id==='runtime:'+j.task.id));
 }
 return s;
}
export class Store{
 constructor(file){this.db=new DatabaseSync(file);this.db.exec('PRAGMA busy_timeout=10000; PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), doc TEXT NOT NULL)');}
 init(memory){validate(memory);this.db.prepare('INSERT INTO state VALUES (1,?)').run(JSON.stringify({schema:'neuralmesh-runtime-state-v1',memory,jobs:[]}));}
 restore(s){validateState(s);require(!s.jobs.some(j=>j.status==='leased'),400,'restore requires quiescent state');this.db.prepare('INSERT INTO state VALUES (1,?)').run(JSON.stringify(s));}
 read(){const r=this.db.prepare('SELECT doc FROM state WHERE id=1').get();require(r,409,'state not initialized');return validateState(JSON.parse(r.doc));}
 tx(fn){this.db.exec('BEGIN IMMEDIATE');try{const s=this.read(),result=fn(s);validateState(s);this.db.prepare('UPDATE state SET doc=? WHERE id=1').run(JSON.stringify(s));this.db.exec('COMMIT');return result;}catch(e){this.db.exec('ROLLBACK');throw e;}}
 submit(input){const t=taskInput(input);return this.tx(s=>{const old=s.jobs.find(j=>j.task.id===t.id);if(old){require(digest(old.task)===digest(t),409,'conflicting task id');return {id:t.id,status:old.status,duplicate:true};}
 require(!s.memory.records.some(r=>r.content.id==='runtime:'+t.id),409,'historical task id already used');
 require(s.jobs.filter(j=>['pending','leased'].includes(j.status)).length<CAP,429,'queue capacity');
 s.jobs.push({task:t,status:'pending',deliveries:0});return {id:t.id,status:'pending',duplicate:false};});}
 claim(now=Date.now()){return this.tx(s=>{for(const j of s.jobs.filter(j=>j.status==='leased'&&j.expires<=now)){j.status=j.deliveries>=MAX_ATTEMPTS?'failed':'pending';delete j.token;delete j.expires;delete j.prior_root;}
 const j=s.jobs.find(j=>j.status==='pending');if(!j)return null;
 j.status='leased';j.deliveries++;j.token=crypto.randomUUID();j.expires=now+LEASE_MS;j.prior_root=s.memory.root;
 return wrap({schema:'neuralmesh-runtime-ticket-v1',task:j.task,token:j.token,delivery:j.deliveries,expires:j.expires,memory:s.memory});});}
 finish(ticket,receipt,now=Date.now()){const t=unwrap(ticket),p=unwrap(receipt);return this.tx(s=>{const j=s.jobs.find(x=>x.task.id===t.task.id);require(j,404,'unknown task');
 if(j.status==='completed'){require(j.receipt_sha===receipt.sha256,409,'conflicting completion');return {id:j.task.id,status:j.status,duplicate:true};}
 require(j.status==='leased'&&j.token===t.token&&j.expires>now&&j.deliveries===t.delivery&&j.prior_root===t.memory.root&&digest(j.task)===digest(t.task),409,'stale lease');
 require(s.memory.records.some(r=>r.chain_sha===t.memory.root)||s.memory.root===t.memory.root,409,'unknown snapshot root');
 verifyReceipt(ticket,receipt);
 assert(append(s.memory,{id:'runtime:'+p.task.id,kind:'runtime-episode',text:taskText(p.task),vector:p.vector,prior_root:p.prior_root,receipt}));
 j.status='completed';j.receipt_sha=receipt.sha256;delete j.token;delete j.expires;delete j.prior_root;
 return {id:j.task.id,status:j.status,duplicate:false};});}
 reject(ticket,now=Date.now()){const t=unwrap(ticket);return this.tx(s=>{const j=s.jobs.find(x=>x.task.id===t.task.id);require(j?.status==='leased'&&j.token===t.token&&j.expires>now,409,'stale lease');j.status=j.deliveries>=MAX_ATTEMPTS?'failed':'pending';delete j.token;delete j.expires;delete j.prior_root;return j.status;});}
 close(){this.db.close();}
}
function candidates(s,role){
 const out=[];
 for(const r of s.records){const c=r.content;
 if(c.kind==='observation'&&c.role===role)out.push({id:c.id,sha:r.content_sha,text:c.text,vector:c.vector,native:c.packet});
 if(c.kind==='runtime-episode')for(const [i,o] of c.receipt.payload.outputs.entries()){const n=unwrap(o.packet);if(n.role===role)out.push({id:c.id+':'+i,sha:o.packet.sha256,text:n.text,vector:o.vector,native:o.packet});}
 }return out;
}
function retrieve(s,role,v){const c=candidates(s,role).map(x=>({...x,score:dot(v,x.vector)})).sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id));assert(c.length);return c[0];}
function route(q,v,c){if(q.recall)return 'recall';if(q.specialist)return q.specialist;const r=rank(v,c)[0].role;require((r==='vision')===Boolean(q.image),422,'route/input modality mismatch');return r;}
function verifyReceipt(ticket,receipt){
 const t=unwrap(ticket),p=unwrap(receipt);assert.equal(t.schema,'neuralmesh-runtime-ticket-v1');validate(t.memory);
 assert.equal(p.schema,'neuralmesh-runtime-receipt-v1');assert.deepEqual(p.task,t.task);assert.equal(p.ticket_sha,ticket.sha256);assert.equal(p.prior_root,t.memory.root);assert.deepEqual(p.encoder,lock.embedding);assert(unit(p.vector));assert.equal(p.outputs.length,t.task.clauses.length);
 for(const role of roles){const rows=p.training[role];assert.equal(rows.length,train[role].length);rows.forEach((x,i)=>{assert.equal(x.text,train[role][i]);assert(unit(x.vector));});assert.deepEqual(p.centroids[role],centroid(rows.map(x=>x.vector)));}
 for(let i=0;i<p.outputs.length;i++){const q=t.task.clauses[i],o=p.outputs[i],n=unwrap(o.packet);assert(unit(o.instruction_vector)&&unit(o.vector));assert.equal(n.role,route(q,o.instruction_vector,p.centroids));assert.equal(n.request,t.task.id+':'+i);assert.equal(n.schema,'neuralmesh-runtime-packet-v1');
 if(n.role==='recall'){const hit=retrieve(t.memory,q.recall,o.instruction_vector);assert.equal(n.record_id,hit.id);assert.equal(n.record_sha,hit.sha);assert.deepEqual(n.native,hit.native);assert.equal(n.text,hit.text);assert.equal(n.status,hit.native.payload.status);}
 else if(expandedRoles.includes(n.role)){assert.deepEqual(n.model,expandedLock[n.role]);assert.equal(n.input_sha,expandedDigest(q));validateExpanded(n.role,q,n.native);assert.equal(n.text,expandedCanonical(n.role,q,n.native));assert.equal(n.status,expandedStatus(n.role));}
 else{assert.deepEqual(n.model,lock[n.role]);assert.equal(n.input_sha,q.image?sha(imageBytes(q.image)):digest(q.text));validateNative(n.role,n.native);assert.equal(n.text,canonical(n.role,q,n.native));assert.equal(n.status,n.role==='generation'?'unverified-generation':'model-observation');}}
 return p;
}
async function model(role){if(expandedRoles.includes(role))return loadExpanded(role);if(process.env.RUNTIME_FETCH_MODELS==='1')await exec('python',['models.py','download','--role',role,'--lock','verified-model-lock.json'],{maxBuffer:2000000,timeout:180000});return loadModel(role);}
export async function work(ticket){
 const t=unwrap(ticket);assert.equal(t.schema,'neuralmesh-runtime-ticket-v1');validate(t.memory);assert.deepEqual(taskInput(t.task),t.task);
 const models={},training={},centroids={},outputs=[];
 try{
 const encoder=models.embedding=await model('embedding');
 for(const role of roles){training[role]=[];for(const text of train[role])training[role].push({text,vector:await encode(encoder,text)});centroids[role]=centroid(training[role].map(x=>x.vector));}
 for(const [i,q] of t.task.clauses.entries()){
  const instruction_vector=await encode(encoder,q.instruction??q.query),role=route(q,instruction_vector,centroids),request=t.task.id+':'+i;
  let n;
  if(role==='recall'){const hit=retrieve(t.memory,q.recall,instruction_vector);n={schema:'neuralmesh-runtime-packet-v1',request,role,record_id:hit.id,record_sha:hit.sha,native:hit.native,text:hit.text,status:hit.native.payload.status};}
  else if(expandedRoles.includes(role)){
   if(!models[role])models[role]=await model(role);
   const native=await inferExpanded(role,q,models[role]);
   n={schema:'neuralmesh-runtime-packet-v1',request,role,model:expandedLock[role],input_sha:expandedDigest(q),native,text:expandedCanonical(role,q,native),status:expandedStatus(role)};
  }else{
   if(!models[role])models[role]=await model(role);const pipe=models[role];let native,input_sha;
   if(role==='vision'){const b=imageBytes(q.image);input_sha=sha(b);const {RawImage}=await import('@huggingface/transformers');const sharp=(await import('sharp')).default;const md=await sharp(b,{limitInputPixels:4000000}).metadata();require(md.width*md.height<=4000000,400,'image too large');const dir=await fs.mkdtemp(path.join(os.tmpdir(),'mesh-'));try{const f=path.join(dir,q.image.mime==='image/png'?'image.png':'image.jpg');await fs.writeFile(f,b);native=await pipe(await RawImage.read(f),{topk:5});}finally{await fs.rm(dir,{recursive:true,force:true});}}
   else{input_sha=digest(q.text);if(role==='embedding')native=await encode(pipe,q.text);else if(role==='generation')native=await pipe(q.text,{max_new_tokens:32,do_sample:false,return_full_text:false});else native=await pipe(q.text);}
   validateNative(role,native);n={schema:'neuralmesh-runtime-packet-v1',request,role,model:lock[role],input_sha,native,text:canonical(role,q,native),status:role==='generation'?'unverified-generation':'model-observation'};
  }
  const vector=await encode(encoder,['generation','math','coding'].includes(n.role)?q.text:n.text);
  outputs.push({packet:wrap(n),instruction_vector,vector});
 }
 const receipt=wrap({schema:'neuralmesh-runtime-receipt-v1',task:t.task,ticket_sha:ticket.sha256,prior_root:t.memory.root,encoder:lock.embedding,vector:await encode(encoder,taskText(t.task)),training,centroids,outputs,source:{run:process.env.GITHUB_RUN_ID??'local',commit:process.env.GITHUB_SHA??'local'}});
 verifyReceipt(ticket,receipt);return receipt;
 }finally{for(const p of Object.values(models))await p.dispose();}
}
export {read,save,verifyReceipt,CAP,LEASE_MS};
