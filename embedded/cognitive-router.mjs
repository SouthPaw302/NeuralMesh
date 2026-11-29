import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import crypto from 'node:crypto';
import {performance} from 'node:perf_hooks';
const lock=JSON.parse(await fs.readFile('verified-model-lock.json','utf8'));
const train=JSON.parse(await fs.readFile('routing-train.json','utf8'));
const roles=Object.keys(lock);
const run=process.env.GITHUB_RUN_ID,commit=process.env.GITHUB_SHA;
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const digest=x=>sha(JSON.stringify(x));
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const unit=v=>Array.isArray(v)&&v.length===384&&v.every(Number.isFinite)&&Math.abs(dot(v,v)-1)<.001;
const normalize=v=>{const n=Math.sqrt(dot(v,v));assert(n>0);return v.map(x=>x/n);};
const centroid=vs=>normalize(vs[0].map((_,i)=>vs.reduce((s,v)=>s+v[i],0)/vs.length));
const rank=(v,c)=>roles.map(role=>({role,score:dot(v,c[role])})).sort((a,b)=>b.score-a.score||a.role.localeCompare(b.role));
const select=r=>r[0].score-r[1].score<.035?[r[0].role,r[1].role]:[r[0].role];
const wrap=p=>({payload:p,sha256:digest(p)});
async function save(file,p){await fs.mkdir(path.dirname(file),{recursive:true});await fs.writeFile(file,JSON.stringify(wrap(p),null,2)+'\n');}
async function read(file){const w=JSON.parse(await fs.readFile(file,'utf8'));assert.equal(w.sha256,digest(w.payload));return w;}
function provenance(p){assert.equal(p.run,run);assert.equal(p.commit,commit);}
async function loadModel(role){
 const {pipeline,env}=await import('@huggingface/transformers');
 env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath=path.resolve('models')+'/';
 const m=lock[role];assert(m);
 assert.equal(sha(await fs.readFile(path.join('models',m.repo,m.file))),m.sha256);
 return pipeline(m.task,m.repo,{device:'cpu',dtype:m.dtype,local_files_only:true});
}
async function encode(pipe,text){const v=(await pipe([text],{pooling:'mean',normalize:true})).tolist()[0];assert(unit(v));return v;}
function canonical(role,q,n){
 switch(role){
 case 'embedding':return q.text;
 case 'sentiment':return q.text+' Sentiment: '+n[0].label;
 case 'entities':return q.text+' Named entities: '+n.map(x=>x.word+' ('+x.entity+')').join(', ');
 case 'generation':return q.text+' '+n[0].generated_text.trim();
 case 'vision':return n.map(x=>x.label).join('; ');
 }
}
function validateNative(role,n){
 const score=x=>Number.isFinite(x.score)&&x.score>=0&&x.score<=1;
 switch(role){
 case 'embedding':assert(unit(n));break;
 case 'sentiment':assert(n.length===1&&['POSITIVE','NEGATIVE'].includes(n[0].label)&&score(n[0]));break;
 case 'entities':assert(Array.isArray(n)&&n.every(x=>typeof x.word==='string'&&typeof x.entity==='string'&&score(x)));break;
 case 'generation':assert(n.length===1&&typeof n[0].generated_text==='string'&&n[0].generated_text.trim());break;
 case 'vision':assert(n.length===5&&n.every(x=>typeof x.label==='string'&&score(x)));break;
 default:throw Error('unknown role');
 }
}
function verifyPlan(p){
 provenance(p);assert.equal(p.schema,'neuralmesh-routing-plan-v1');assert.deepEqual(p.encoder,lock.embedding);
 assert.deepEqual(Object.keys(p.training),roles);
 for(const role of roles){const rows=p.training[role];assert.equal(rows.length,train[role].length);rows.forEach((r,i)=>{assert.equal(r.text,train[role][i]);assert(unit(r.vector));});assert.deepEqual(p.centroids[role],centroid(rows.map(x=>x.vector)));}
 assert.deepEqual(p.tasks.map(t=>t.id),tasks.map(t=>t.id));
 p.tasks.forEach((t,i)=>{assert.equal(t.requests.length,tasks[i].requests.length);t.requests.forEach((r,j)=>{assert.deepEqual(r.request,tasks[i].requests[j]);assert(unit(r.vector));assert.deepEqual(r.rank,rank(r.vector,p.centroids));assert.deepEqual(r.selected,select(r.rank));});assert.deepEqual(t.roles,[...new Set(t.requests.flatMap(r=>r.selected))].sort());});
}
export {lock,train,roles,loadModel,encode,centroid,rank,select,validateNative,canonical,digest,unit};
if(process.argv[1] && import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href){
const tasks=JSON.parse(await fs.readFile('routing-tasks.json','utf8'));
const [mode,a,b,c]=process.argv.slice(2);
if(mode==='plan'){
 const pipe=await loadModel('embedding'),training={},centroids={};
 for(const role of roles){training[role]=[];for(const text of train[role])training[role].push({text,vector:await encode(pipe,text)});centroids[role]=centroid(training[role].map(r=>r.vector));}
 const planned=[];
 for(const t of tasks){const requests=[];for(const request of t.requests){const vector=await encode(pipe,request.instruction),r=rank(vector,centroids);requests.push({request,vector,rank:r,selected:select(r)});}planned.push({id:t.id,requests,roles:[...new Set(requests.flatMap(r=>r.selected))].sort()});}
 const p={schema:'neuralmesh-routing-plan-v1',run,commit,encoder:lock.embedding,training,centroids,tasks:planned};
 verifyPlan(p);await save(a,p);await pipe.dispose();
 console.log(JSON.stringify(planned.map(t=>({id:t.id,roles:t.roles,requests:t.requests.map(r=>({id:r.request.id,selected:r.selected,margin:r.rank[0].score-r.rank[1].score}))})),null,2));
}else if(mode==='roles'){
 const w=await read(a);verifyPlan(w.payload);const task=w.payload.tasks.find(t=>t.id===b);assert(task);console.log(task.roles.join(' '));
}else if(mode==='execute'){
 const w=await read(a);verifyPlan(w.payload);const t=w.payload.tasks.find(t=>t.id===b);assert(t);
 const models={},loads=[],executions=[];
 for(const role of t.roles){const start=performance.now();models[role]=await loadModel(role);loads.push({role,model:lock[role],ms:performance.now()-start});}
 for(const r of t.requests)for(const role of r.selected){
  const q=r.request,pipe=models[role],start=performance.now();
  let native,input_sha;
  if(role==='vision'){
   const {RawImage}=await import('@huggingface/transformers');const file=path.resolve(q.image);
   input_sha=sha(await fs.readFile(file));native=await pipe(await RawImage.read(file),{topk:5});
  }else{
   input_sha=digest(q.text);
   if(role==='embedding')native=await encode(pipe,q.text);
   else if(role==='generation')native=await pipe(q.text,{max_new_tokens:16,do_sample:false,return_full_text:false});
   else native=await pipe(q.text);
  }
  validateNative(role,native);
  const output={schema:'neuralmesh-routed-semantic-packet-v1',request:q.id,role,model:lock[role],input_sha,native,text:canonical(role,q,native),status:role==='generation'?'unverified-generation':'model-observation',ms:performance.now()-start};
  executions.push(wrap(output));
 }
 for(const pipe of Object.values(models))await pipe.dispose();
 const p={schema:'neuralmesh-routing-receipt-v1',run,commit,task:t.id,plan_sha:w.sha256,loads,executions};
 await save(path.join(c,t.id+'.json'),p);console.log(JSON.stringify({task:t.id,loaded:loads.map(l=>l.role),executions:executions.map(e=>({request:e.payload.request,role:e.payload.role,ms:e.payload.ms}))},null,2));
}else if(mode==='evaluate'){
 const w=await read(a),p=w.payload;verifyPlan(p);
 const truth=JSON.parse(await fs.readFile('routing-truth.json','utf8'));
 const receipts=[];
 for(const e of await fs.readdir(b,{withFileTypes:true})){const dir=path.join(b,e.name);if(e.isDirectory()){for(const f of await fs.readdir(dir))if(f.endsWith('.json'))receipts.push((await read(path.join(dir,f))).payload);}else if(e.name.endsWith('.json'))receipts.push((await read(dir)).payload);}
 assert.deepEqual(receipts.map(r=>r.task).sort(),tasks.map(t=>t.id).sort());
 const counts=Object.fromEntries(roles.map(r=>[r,{total:0,top1:0,covered:0}]));
 let top1=0,covered=0,calls=0,exact=0,loads=0;const details=[];
 for(const t of p.tasks){
  const receipt=receipts.find(r=>r.task===t.id);provenance(receipt);assert.equal(receipt.schema,'neuralmesh-routing-receipt-v1');assert.equal(receipt.plan_sha,w.sha256);
  assert.deepEqual(receipt.loads.map(l=>l.role),t.roles);
  for(const l of receipt.loads){assert.deepEqual(l.model,lock[l.role]);assert(Number.isFinite(l.ms)&&l.ms>0);}
  loads+=receipt.loads.length;
  const expected=t.requests.flatMap(r=>r.selected.map(role=>[r.request.id,role]));
  assert.deepEqual(receipt.executions.map(e=>[e.payload.request,e.payload.role]),expected);
  let taskExact=true;
  for(const r of t.requests){const target=truth[r.request.id];assert(roles.includes(target));const hit=r.selected.includes(target);const first=r.rank[0].role===target;
   counts[target].total++;counts[target].covered+=Number(hit);counts[target].top1+=Number(first);top1+=Number(first);covered+=Number(hit);calls+=r.selected.length;
   taskExact&&=r.selected.length===1&&hit;details.push({request:r.request.id,target,selected:r.selected,top1:first,covered:hit});
  }
  exact+=Number(taskExact);
  for(const e of receipt.executions){const n=e.payload,q=t.requests.find(r=>r.request.id===n.request).request;assert.equal(e.sha256,digest(n));assert.equal(n.schema,'neuralmesh-routed-semantic-packet-v1');assert.deepEqual(n.model,lock[n.role]);assert(Number.isFinite(n.ms)&&n.ms>0);assert(/^[a-f0-9]{64}$/.test(n.input_sha));if(n.role!=='vision')assert.equal(n.input_sha,digest(q.text));validateNative(n.role,n.native);assert.equal(n.text,canonical(n.role,q,n.native));assert.equal(n.status,n.role==='generation'?'unverified-generation':'model-observation');}
 }
 assert.equal(Object.keys(truth).length,30);assert(Object.values(counts).every(x=>x.total===6));
 const gates={top1:top1>=28,coverage:covered>=29&&Object.values(counts).every(x=>x.covered>=5),precision:covered/calls>=.85,savings:1-calls/150>=.6,exact:exact>=18};
 const report={schema:'neuralmesh-routing-proof-v1',tasks:20,clauses:30,top1,covered,precision:covered/calls,exact_tasks:exact,calls,loads,call_reduction:1-calls/150,load_reduction:1-loads/100,baseline:{static_single:{calls:30,coverage:6},exhaustive:{calls:150,coverage:30,loads:100}},per_family:counts,gates,accepted:Object.values(gates).every(Boolean),details};
 await fs.mkdir(c,{recursive:true});await fs.writeFile(path.join(c,'metrics.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report,null,2));
}else throw Error('unknown mode');

}
