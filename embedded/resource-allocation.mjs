import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {performance} from 'node:perf_hooks';
import {pathToFileURL} from 'node:url';
import {lock,loadModel,encode,validateNative,digest,unit} from './cognitive-router.mjs';
import {expandedLock,loadExpanded,inferExpanded,validateExpanded,expandedDigest,expandedInput} from './expanded-specialists.mjs';
import {classify,verify as verifyCheckpoint} from './continuous-learning.mjs';
import {wrap,unwrap,hash} from './experiential-memory.mjs';
const exec=promisify(execFile),models={...lock,...expandedLock},run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const read=async f=>JSON.parse(await fs.readFile(f,'utf8'));
async function save(f,p){await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p)+'\n');}
const bytes=r=>models[r].bytes??Object.values(models[r].artifacts).reduce((s,x)=>s+x.bytes,0);
export const standard={workers:20,totalBytes:5000000000,jobBytes:2000000000,workUnits:4096,batch:2};
const constrained={...standard,workers:4,totalBytes:250000000};
const checkpoint=async()=>{const w=await read('evidence/stage16/generation-2.json');verifyCheckpoint(w);return w;};
function clean(s,n){return typeof s==='string'&&s.trim()&&s.length<=n;}
function input(q,role){
 assert(q&&/^[a-zA-Z0-9_-]{1,64}$/.test(q.id)&&clean(q.instruction,500)&&['urgent','normal'].includes(q.priority));
 assert(Object.hasOwn(models,role));
 const base={id:q.id,instruction:q.instruction,priority:q.priority};
 if(role==='vision'){
  assert(!q.text&&!q.context&&!q.audio&&q.image?.mime==='image/png'&&typeof q.image.base64==='string'&&q.image.base64.length<=700000);
  const b=Buffer.from(q.image.base64,'base64');assert(b.length>=24&&b.length<=512000&&b.toString('base64')===q.image.base64&&b.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])));
  const w=b.readUInt32BE(16),h=b.readUInt32BE(20);assert(w>0&&h>0&&w*h<=4000000);
  return {...base,image:q.image};
 }
 assert(!q.image);
 if(Object.hasOwn(expandedLock,role))return {...base,...expandedInput({...q,specialist:role})};
 assert(clean(q.text,2000)&&!q.context&&!q.audio);
 return {...base,text:q.text};
}
const work=(q,r)=>r==='vision'?512:r==='audio'?Math.ceil(Buffer.from(q.audio.base64,'base64').length/32000)*64:Math.ceil(((q.text??'').length+(q.context??'').length)/4)+({math:512,coding:64,generation:16,translation:128}[r]??32);
export function schedule(rows,limits=standard){
  for(const r of rows){assert.deepEqual(r.task,input(r.task,r.role));assert(unit(r.vector));}
  return scheduleMeasured(rows.map(({task,role})=>({id:task.id,priority:task.priority,role,bytes:bytes(role),units:work(task,role)})),limits);
}
export function scheduleMeasured(rows,limits=standard){
 for(const k of ['workers','totalBytes','jobBytes','workUnits','batch'])assert(Number.isSafeInteger(limits[k])&&limits[k]>0);
 assert(limits.workers<=20&&limits.batch<=8);
 const seen=new Set(),groups=[],deferred=[];
  for(const r of rows){assert(!seen.has(r.id));seen.add(r.id);assert(Number.isSafeInteger(r.bytes)&&r.bytes>0&&Number.isSafeInteger(r.units)&&r.units>0);}
  const sorted=[...rows].sort((a,b)=>Number(b.priority==='urgent')-Number(a.priority==='urgent')||(b.coverage??0)-(a.coverage??0)||a.id.localeCompare(b.id));
 for(const r of sorted){
   const {id,units:w,bytes:b,priority}=r;
   if(w>limits.workUnits||b>limits.jobBytes){deferred.push({id,reason:'per-worker budget'});continue;}
   let g=priority==='urgent'?null:groups.find(g=>g.priority==='normal'&&g.role===r.role&&g.bytes===b&&g.tasks.length<limits.batch&&g.units+w<=limits.workUnits);
   if(!g){g={role:r.role,priority,bytes:b,units:0,tasks:[]};groups.push(g);}
   g.tasks.push(id);g.units+=w;
 }
 const jobs=[];let total=0;
 for(const g of groups){if(jobs.length>=limits.workers||total+g.bytes>limits.totalBytes){for(const id of g.tasks)deferred.push({id,reason:'global budget'});continue;}jobs.push({id:'worker-'+String(jobs.length).padStart(2,'0'),...g});total+=g.bytes;}
 return {jobs,deferred,totalBytes:total,workerCount:jobs.length};
}
export function verifyPlan(w,cp){
 const p=unwrap(w);assert.equal(p.schema,'neuralmesh-resource-plan-v1');assert.equal(p.run,run);assert.equal(p.commit,commit);assert.equal(p.checkpoint,cp.sha256);assert.deepEqual(p.models,models);
 for(const r of p.rows){assert.equal(r.role,classify(cp,r.vector));assert.deepEqual(r.task,input(r.task,r.role));}
 assert.deepEqual(p.allocation,schedule(p.rows,p.limits));
 assert.deepEqual(p.constrained,schedule(p.rows,constrained));
 return p;
}
async function prepare(q,dir){
 const {speech,image,...base}=q;
 if(image){assert(['cat','coffee'].includes(image));const b=await fs.readFile(path.join(dir,image+'.png'));return {...base,image:{mime:'image/png',base64:b.toString('base64')}};}
 if(speech){const wav=path.join(dir,q.id+'.wav'),pcm=path.join(dir,q.id+'.pcm');await exec('espeak-ng',['-v','en-us','-s','140','-w',wav,speech]);await exec('ffmpeg',['-hide_banner','-loglevel','error','-y','-i',wav,'-ac','1','-ar','16000','-f','s16le',pcm]);return {...base,audio:{encoding:'pcm_s16le',sample_rate:16000,base64:(await fs.readFile(pcm)).toString('base64')}};}
 return base;
}
async function load(r){
 if(Object.hasOwn(expandedLock,r))return loadExpanded(r);
 if(process.env.RUNTIME_FETCH_MODELS==='1')await exec('python',['models.py','download','--role',r,'--lock','verified-model-lock.json'],{timeout:420000,maxBuffer:4000000});
 return loadModel(r);
}
function inputHash(q,r){return Object.hasOwn(expandedLock,r)?expandedDigest(q):r==='vision'?sha(Buffer.from(q.image.base64,'base64')):digest(q.text);}
async function infer(q,r,pipe){
 if(Object.hasOwn(expandedLock,r))return inferExpanded(r,q,pipe);
 let n;
 if(r==='vision'){const {RawImage}=await import('@huggingface/transformers');const dir=await fs.mkdtemp(path.join(os.tmpdir(),'mesh-resource-'));try{const file=path.join(dir,'image.png');await fs.writeFile(file,Buffer.from(q.image.base64,'base64'));n=await pipe(await RawImage.read(file),{topk:5});}finally{await fs.rm(dir,{recursive:true,force:true});}}
 else if(r==='embedding')n=await encode(pipe,q.text);
 else if(r==='generation')n=await pipe(q.text,{max_new_tokens:16,do_sample:false,return_full_text:false});
 else n=await pipe(q.text);
 validateNative(r,n);return n;
}
export async function executeJob(plan,cp,id){
 const p=verifyPlan(plan,cp),j=p.allocation.jobs.find(x=>x.id===id);assert(j);
 const start=performance.now(),pipe=await load(j.role),loadMs=performance.now()-start,outputs=[];
 try{for(const id of j.tasks){const q=p.rows.find(x=>x.task.id===id).task,t=performance.now(),native=await infer(q,j.role,pipe);outputs.push({id,role:j.role,input_sha:inputHash(q,j.role),native,ms:performance.now()-t});}}
 finally{await pipe.dispose();}
 return wrap({schema:'neuralmesh-resource-receipt-v1',run,commit,plan_sha:plan.sha256,job:j.id,role:j.role,model:models[j.role],model_loads:1,locked_bytes:j.bytes,load_ms:loadMs,peak_rss_kib:process.resourceUsage().maxRSS,outputs});
}
function checkReceipt(w,j,p,plan){
 const r=unwrap(w);assert.equal(r.schema,'neuralmesh-resource-receipt-v1');assert.equal(r.run,run);assert.equal(r.commit,commit);assert.equal(r.plan_sha,plan.sha256);assert.equal(r.job,j.id);assert.equal(r.role,j.role);assert.deepEqual(r.model,models[j.role]);assert.equal(r.model_loads,1);assert.equal(r.locked_bytes,j.bytes);assert(Number.isFinite(r.load_ms)&&r.load_ms>=0&&r.peak_rss_kib>0);assert.deepEqual(r.outputs.map(x=>x.id),j.tasks);
 for(const o of r.outputs){const q=p.rows.find(x=>x.task.id===o.id).task;assert.equal(o.role,j.role);assert.equal(o.input_sha,inputHash(q,j.role));assert(Number.isFinite(o.ms)&&o.ms>=0);if(Object.hasOwn(expandedLock,o.role))validateExpanded(o.role,q,o.native);else validateNative(o.role,o.native);}
 return r;
}
function behavior(r,n,e){
 if(r==='embedding'||r==='generation')return true;
 if(r==='sentiment')return n[0].label===e;
 if(r==='entities')return e.every(x=>n.some(y=>y.word.toLowerCase()===x.toLowerCase()&&/PER|LOC/.test(y.entity)));
 if(r==='vision')return n.some(x=>new RegExp(e,'i').test(x.label));
 if(r==='math')return Number(n[0].generated_text.match(/-?\d+(?:\.\d+)?/g)?.at(-1))===e;
 if(r==='coding')return new RegExp(e).test(n[0].generated_text);
 if(r==='reasoning')return n.answer.toLowerCase().trim()===e.toLowerCase();
 if(r==='translation'||r==='audio')return e.every(x=>new RegExp(x,'i').test(r==='audio'?n.text:n[0].translation_text));
 return false;
}
export function makePlan(rows,cp,limits=standard){const w=wrap({schema:'neuralmesh-resource-plan-v1',run,commit,checkpoint:cp.sha256,models,limits,rows,allocation:schedule(rows,limits),constrained:schedule(rows,constrained)});verifyPlan(w,cp);return w;}
export function normalizeResourceTask(q,role){return input(q,role);}
async function main(){const [mode,a,b,c]=process.argv.slice(2),cp=await checkpoint();
 if(mode==='plan'){
  const fixtures=await read('resource-fixtures.json'),pipe=await loadModel('embedding'),rows=[];
  try{for(const f of fixtures){const q=await prepare(f,b),vector=await encode(pipe,q.instruction),role=classify(cp,vector);rows.push({task:input(q,role),vector,role});}}finally{await pipe.dispose();}
  const w=wrap({schema:'neuralmesh-resource-plan-v1',run,commit,checkpoint:cp.sha256,models,limits:standard,rows,allocation:schedule(rows,standard),constrained:schedule(rows,constrained)});
  verifyPlan(w,cp);assert(w.payload.allocation.jobs.length>0);await save(a,w);console.log(JSON.stringify({allocation:w.payload.allocation,constrained:w.payload.constrained}));
 }else if(mode==='worker'){const w=await read(a),r=await executeJob(w,cp,b);await save(c,r);console.log(JSON.stringify({job:b,role:r.payload.role,outputs:r.payload.outputs.map(x=>x.id),load_ms:r.payload.load_ms,peak_rss_kib:r.payload.peak_rss_kib}));}
 else if(mode==='evaluate'){
  const w=await read(a),p=verifyPlan(w,cp),truth=await read('resource-truth.json'),fixtures=await read('resource-fixtures.json'),details=[],receipts=[];
  assert.deepEqual(p.rows.map(x=>x.task.id),fixtures.map(x=>x.id));
  for(const row of p.rows){const f=fixtures.find(x=>x.id===row.task.id);assert.equal(row.task.instruction,f.instruction);assert.equal(row.task.priority,f.priority);if(f.text)assert.equal(row.task.text,f.text);if(f.context)assert.equal(row.task.context,f.context);}
  const ids=p.allocation.jobs.flatMap(j=>j.tasks);assert.equal(new Set(ids).size,20);assert.equal(ids.length,20);assert.equal(p.allocation.deferred.length,0);
  for(const j of p.allocation.jobs){const receipt=await read(path.join(b,j.id+'.json')),r=checkReceipt(receipt,j,p,w);receipts.push(receipt);for(const o of r.outputs){const t=truth[o.id],correct=o.role===t.role;details.push({id:o.id,role:o.role,correct,behavior:correct&&behavior(o.role,o.native,t.expected),ms:o.ms});}}
  const counts=Object.fromEntries(Object.keys(models).map(r=>[r,details.filter(x=>x.role===r&&x.behavior).length]));
  const loads=receipts.reduce((s,r)=>s+r.payload.model_loads,0),volume=receipts.reduce((s,r)=>s+r.payload.locked_bytes,0),baseline=p.rows.reduce((s,r)=>s+bytes(r.role),0);
  const urgent=p.rows.filter(r=>r.task.priority==='urgent').map(r=>r.task.id);
  const constrainedIds=p.constrained.jobs.flatMap(j=>j.tasks);
  const tamper=structuredClone(w);tamper.payload.allocation.jobs[0].bytes=1;assert.throws(()=>verifyPlan(tamper,cp));assert.throws(()=>verifyPlan(wrap(tamper.payload),cp));
  assert.throws(()=>schedule([...p.rows,p.rows[0]],standard));assert.throws(()=>schedule(p.rows,{...standard,workers:21}));assert.throws(()=>input({id:'bad',priority:'normal',instruction:'Read',image:{mime:'image/png',base64:'AAAA'}},'vision'));
  const gates={admitted:ids.length===20,workers:loads<=14,routes:details.every(x=>x.correct),behavior:details.filter(x=>x.behavior).length>=18&&Object.values(counts).every(x=>x>=1),loads:loads===p.allocation.workerCount&&loads<=15,volume:volume<=.75*baseline,budget:p.allocation.totalBytes===volume&&volume<=standard.totalBytes&&p.allocation.jobs.every(j=>j.bytes<=standard.jobBytes&&j.units<=standard.workUnits),constrained:p.constrained.deferred.length>0&&urgent.every(id=>constrainedIds.includes(id))&&p.constrained.totalBytes<=constrained.totalBytes&&p.constrained.workerCount<=constrained.workers,integrity:true};
  const metrics={schema:'neuralmesh-resource-proof-v1',accepted:Object.values(gates).every(Boolean),run,commit,plan_sha:w.sha256,checkpoint:cp.sha256,tasks:20,workers:loads,baseline_workers:20,model_loads:loads,baseline_loads:20,locked_bytes:volume,baseline_locked_bytes:baseline,planner_loads:1,planner_locked_bytes:bytes('embedding'),behavior:details.filter(x=>x.behavior).length,routes:details.filter(x=>x.correct).length,constrained:{workers:p.constrained.workerCount,admitted:constrainedIds.length,deferred:p.constrained.deferred.length,bytes:p.constrained.totalBytes},peak_rss_kib:Math.max(...receipts.map(r=>r.payload.peak_rss_kib)),gates,details};
  await save(path.join(c,'metrics.json'),metrics);await save(path.join(c,'plan.json'),w);await save(path.join(c,'receipts.json'),receipts);console.log(JSON.stringify(metrics));
 }else throw Error('unknown mode');}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)await main();
