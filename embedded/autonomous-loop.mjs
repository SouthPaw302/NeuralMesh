import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {lock,train,roles,loadModel,encode,centroid,rank,validateNative,canonical,digest,unit} from './cognitive-router.mjs';
import {validate,append,invariants,hash,wrap,unwrap} from './experiential-memory.mjs';
const goals=JSON.parse(await fs.readFile('autonomous-goals.json','utf8'));
const run=process.env.GITHUB_RUN_ID,commit=process.env.GITHUB_SHA;
const root='33998a286c0180f9e26fc2f3548da312ea153d4f752ccabf1cf568936f5eeaa6';
const images=['cat.png','coffee.png','rocket.png','astronaut.png'];
const prior=()=>fs.readFile('memory/snapshot-v2.json','utf8').then(JSON.parse).then(s=>{validate(s);assert.equal(s.records.length,50);assert.equal(s.root,root);return s;});
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
async function save(f,p){await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p)+'\n');}
async function read(f){return JSON.parse(await fs.readFile(f,'utf8'));}
function parse(t){
 assert(typeof t.goal==='string'&&t.goal.length<=800);
 const clauses=t.goal.split('; ');assert(clauses.length>=1&&clauses.length<=2);
 return clauses.map((x,i)=>{
  const pieces=x.split(' :: ');assert.equal(pieces.length,2);const [instruction,value]=pieces;
  assert(instruction.trim()&&value.trim()&&value.length<=400);
  const id=t.id+'-'+i,m=/^Recall (\w+)$/.exec(instruction);
  if(m){assert(roles.includes(m[1]));return {id,instruction,recall:m[1],query:value};}
  assert(!/^Recall\b/i.test(instruction));
  if(value.startsWith('image=')){const image=value.slice(6);assert(images.includes(image));return {id,instruction,image};}
  assert(value.startsWith('text=')&&value.slice(5).trim());return {id,instruction,text:value.slice(5)};
 });
}
function recallRank(s,role,v){assert(unit(v));return s.records.filter(r=>r.content.kind==='observation'&&r.content.role===role).map(r=>({id:r.content.id,score:dot(r.content.vector,v)})).sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id));}
function checkPlan(w,s){
 const p=unwrap(w);assert.equal(p.schema,'neuralmesh-autonomous-plan-v1');assert.equal(p.run,run);assert.equal(p.commit,commit);assert.equal(p.prior_root,s.root);assert.deepEqual(p.encoder,lock.embedding);
 for(const r of roles){const rows=p.training[r];assert.equal(rows.length,train[r].length);rows.forEach((x,i)=>{assert.equal(x.text,train[r][i]);assert(unit(x.vector));});assert.deepEqual(p.centroids[r],centroid(rows.map(x=>x.vector)));}
 assert.deepEqual(p.tasks.map(t=>t.id),goals.map(t=>t.id));
 p.tasks.forEach((t,i)=>{assert.equal(t.goal,goals[i].goal);assert.deepEqual(t.clauses.map(x=>x.request),parse(goals[i]));assert(unit(t.vector));
 for(const x of t.clauses){assert(unit(x.vector));if(x.request.recall){assert.equal(x.role,'recall');assert.deepEqual(x.rank,recallRank(s,x.request.recall,x.vector));}else{assert.deepEqual(x.rank,rank(x.vector,p.centroids));assert.equal(x.role,x.rank[0].role);assert.equal(x.role==='vision',Boolean(x.request.image));}}
 assert.deepEqual(t.roles,[...new Set(['embedding',...t.clauses.filter(x=>x.role!=='recall').map(x=>x.role)])].sort());});
 return p;
}
function checkPacket(w,x,s){
 const n=unwrap(w),q=x.request;assert.equal(n.schema,'neuralmesh-autonomous-packet-v1');assert.equal(n.request,q.id);assert.equal(n.role,x.role);
 if(n.role==='recall'){const target=s.records.find(r=>r.content.id===x.rank[0].id);assert(target);assert.equal(n.record_id,target.content.id);assert.equal(n.record_sha,target.content_sha);assert.deepEqual(n.native,target.content.packet);assert.deepEqual(n.rank,x.rank);assert.equal(n.text,target.content.text);assert.equal(n.status,target.content.packet.payload.status);}
 else{assert.deepEqual(n.model,lock[n.role]);validateNative(n.role,n.native);assert.equal(n.text,canonical(n.role,q,n.native));assert.equal(n.status,n.role==='generation'?'unverified-generation':'model-observation');assert(/^[a-f0-9]{64}$/.test(n.input_sha));if(n.role!=='vision')assert.equal(n.input_sha,digest(q.text));}
 return n;
}
async function execute(x,models,s){
 const q=x.request,role=x.role;
 if(role==='recall'){
  const target=s.records.find(r=>r.content.id===x.rank[0].id).content;
  return wrap({schema:'neuralmesh-autonomous-packet-v1',request:q.id,role,record_id:target.id,record_sha:hash(target),native:target.packet,text:target.text,status:target.packet.payload.status,rank:x.rank});
 }
 let native,input_sha;
 if(role==='vision'){
  const {RawImage}=await import('@huggingface/transformers');
  input_sha=crypto.createHash('sha256').update(await fs.readFile(q.image)).digest('hex');native=await models[role](await RawImage.read(path.resolve(q.image)),{topk:5});
 }else{
  input_sha=digest(q.text);
  if(role==='embedding')native=await encode(models[role],q.text);
  else if(role==='generation')native=await models[role](q.text,{max_new_tokens:16,do_sample:false,return_full_text:false});
  else native=await models[role](q.text);
 }
 return wrap({schema:'neuralmesh-autonomous-packet-v1',request:q.id,role,model:lock[role],input_sha,native,text:canonical(role,q,native),status:role==='generation'?'unverified-generation':'model-observation'});
}
async function retry(fn,verify,inject=false){
 const attempts=[];
 for(let i=1;i<=2;i++){
  let w;
  try{w=await fn();if(inject&&i===1)w={...w,sha256:'0'.repeat(64)};verify(w);attempts.push({attempt:i,accepted:true,sha256:w.sha256});return {packet:w,attempts};}
  catch(e){attempts.push({attempt:i,accepted:false,reason:String(e.message).slice(0,180),sha256:w?.sha256??null});}
 }
 throw Error('retry budget exhausted: '+JSON.stringify(attempts));
}
async function safetyTests(){
 for(const goal of ['delete arbitrary file','Recognize object :: image=../secret','Recall invalid :: example','One :: text=x; Two :: text=y; Three :: text=z','Do :: text='])assert.throws(()=>parse({id:'invalid',goal}));
 let calls=0;await assert.rejects(()=>retry(async()=>{calls++;return wrap({x:1});},()=>{throw Error('reject');}),/retry budget exhausted/);assert.equal(calls,2);
 return {invalid_goals_rejected:5,retry_budget_exhaustion:true};
}
async function files(dir){const out=[];for(const e of await fs.readdir(dir,{withFileTypes:true})){const p=path.join(dir,e.name);if(e.isDirectory())out.push(...await files(p));else if(e.name.endsWith('.json'))out.push(p);}return out.sort();}
const [mode,a,b,c]=process.argv.slice(2);
if(mode==='plan'){
 const s=await prior(),pipe=await loadModel('embedding'),training={},centroids={};
 for(const r of roles){training[r]=[];for(const text of train[r])training[r].push({text,vector:await encode(pipe,text)});centroids[r]=centroid(training[r].map(x=>x.vector));}
 const tasks=[];
 for(const t of goals){const clauses=[];for(const request of parse(t)){const vector=await encode(pipe,request.recall?request.query:request.instruction),r=request.recall?recallRank(s,request.recall,vector):rank(vector,centroids);clauses.push({request,vector,rank:r,role:request.recall?'recall':r[0].role});}tasks.push({...t,vector:await encode(pipe,t.goal),clauses,roles:[...new Set(['embedding',...clauses.filter(x=>x.role!=='recall').map(x=>x.role)])].sort()});}
 await pipe.dispose();const w=wrap({schema:'neuralmesh-autonomous-plan-v1',run,commit,prior_root:s.root,encoder:lock.embedding,training,centroids,tasks});
 checkPlan(w,s);await save(a,w);console.log(JSON.stringify(tasks.map(t=>({id:t.id,roles:t.roles,clauses:t.clauses.map(x=>x.role)}))));
}else if(mode==='roles'){
 const s=await prior(),p=checkPlan(await read(a),s),t=p.tasks.find(x=>x.id===b);assert(t);console.log(t.roles.join(' '));
}else if(mode==='execute'){
 const s=await prior(),w=await read(a),p=checkPlan(w,s),t=p.tasks.find(x=>x.id===b);assert(t);
 const models={},outputs=[];for(const role of t.roles)models[role]=await loadModel(role);
 // Independently re-encode the episode and recall queries on the worker.
 const vector=await encode(models.embedding,t.goal);assert(dot(vector,t.vector)>=.999);
 for(const x of t.clauses){
  if(x.role==='recall'){const v=await encode(models.embedding,x.request.query);assert(dot(v,x.vector)>=.999);assert.equal(recallRank(s,x.request.recall,v)[0].id,x.rank[0].id);}
  const inject=['goal-00-0','goal-01-0'].includes(x.request.id);
  outputs.push(await retry(()=>execute(x,models,s),p=>checkPacket(p,x,s),inject));
 }
 for(const model of Object.values(models))await model.dispose();
 const receipt=wrap({schema:'neuralmesh-autonomous-receipt-v1',run,commit,task:t.id,goal:t.goal,vector,prior_root:s.root,plan_sha:w.sha256,loaded:t.roles,outputs});
 await save(path.join(c,t.id+'.json'),receipt);
 console.log(JSON.stringify({task:t.id,outputs:outputs.map(o=>({role:o.packet.payload.role,attempts:o.attempts.length,text:o.packet.payload.text}))}));
}else if(mode==='evaluate'){
 const s=await prior(),old=structuredClone(s),w=await read(a),p=checkPlan(w,s),truth=await read('autonomous-truth.json'),ff=await files(b);
 const receipts=await Promise.all(ff.map(read));assert.deepEqual(receipts.map(x=>unwrap(x).task).sort(),goals.map(t=>t.id).sort());
 let routes=0,recalls=0,behavior=0,recovered=0,calls=0;const details=[],seen=new Set();
 for(const t of p.tasks){
  const rw=receipts.find(x=>x.payload.task===t.id),r=unwrap(rw);assert.equal(r.schema,'neuralmesh-autonomous-receipt-v1');assert.equal(r.run,run);assert.equal(r.commit,commit);assert.equal(r.goal,t.goal);assert.equal(r.prior_root,root);assert.equal(r.plan_sha,w.sha256);assert.deepEqual(r.loaded,t.roles);assert(unit(r.vector)&&dot(r.vector,t.vector)>=.999);assert.equal(r.outputs.length,t.clauses.length);
  for(let i=0;i<t.clauses.length;i++){
   const x=t.clauses[i],o=r.outputs[i],n=checkPacket(o.packet,x,old),g=truth[n.request];assert(g);assert(!seen.has(n.request));seen.add(n.request);
   const inject=['goal-00-0','goal-01-0'].includes(n.request);
   assert.equal(o.attempts.length,inject?2:1);
   assert.equal(o.attempts.at(-1).sha256,o.packet.sha256);assert.equal(o.attempts.at(-1).accepted,true);assert.equal(o.attempts.at(-1).attempt,o.attempts.length);
   if(inject){assert.equal(o.attempts[0].attempt,1);assert.equal(o.attempts[0].accepted,false);assert.equal(o.attempts[0].sha256,'0'.repeat(64));assert(o.attempts[0].reason);recovered++;}
   let good=false;
   if(g.role==='recall'){
    const target=old.records.find(v=>v.content.id===g.target).content,got=old.records.find(v=>v.content.id===n.record_id)?.content;
    good=n.role==='recall'&&(n.record_id===g.target||(target.role==='vision'&&got?.role==='vision'&&target.input_sha===got.input_sha));recalls+=Number(good);
   }else{
    routes+=Number(n.role===g.role);calls+=o.attempts.length;good=n.role===g.role;
    if(good&&g.label)good=n.native[0].label===g.label;
    if(good&&g.words)good=g.words.every(word=>n.native.some(z=>z.word.toLowerCase()===word.toLowerCase()&&/PER|LOC/.test(z.entity)));
    if(good&&g.pattern)good=n.native.some(z=>new RegExp(g.pattern,'i').test(z.label));
    if(good&&g.role==='generation')good=n.native[0].generated_text.trim().length>0&&n.status==='unverified-generation';
    behavior+=Number(good);
   }
   details.push({request:n.request,expected:g.role,actual:n.role,accepted:good,attempts:o.attempts.length,record:n.record_id??null});
  }
  assert(append(s,{id:'episode:'+run+':'+r.task,kind:'episode',text:r.goal,vector:r.vector,prior_root:root,receipt:rw,source:{run,commit}}));
 }
 assert.equal(seen.size,25);assert.equal(Object.keys(truth).length,25);assert.equal(s.records.length,70);assert.deepEqual(s.records.slice(0,50),old.records);validate(s);
 const tests={...invariants(s),...await safetyTests()},accepted=routes===20&&recalls===5&&behavior===20&&recovered===2&&calls===22;
 const metrics={schema:'neuralmesh-autonomous-proof-v1',accepted,run,commit,tasks:20,clauses:25,routes,recalls,behavior,recovered,specialist_attempts:calls,records:70,original_records:50,appended:20,prior_root:root,root:s.root,tests,details};
 await save(path.join(c,'snapshot-v3.json'),s);await save(path.join(c,'metrics.json'),metrics);console.log(JSON.stringify(metrics,null,2));
}else if(mode==='verify'){
 const s=await prior(),next=validate(await read(a)),m=await read(b);assert(m.accepted&&m.root===next.root&&m.prior_root===s.root);assert.equal(next.records.length,70);assert.deepEqual(next.records.slice(0,50),s.records);
 assert(next.records.slice(50).every(r=>r.content.kind==='episode'&&r.content.prior_root===s.root));
 console.log(JSON.stringify({verified:70,root:next.root,original_preserved:50,tests:invariants(next)}));
}else throw Error('unknown mode');
