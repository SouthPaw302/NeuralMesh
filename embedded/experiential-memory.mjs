import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import crypto from 'node:crypto';
const lock=JSON.parse(await fs.readFile('verified-model-lock.json','utf8'));
const expandedLock=JSON.parse(await fs.readFile('expanded-model-lock.json','utf8'));
const SOURCE_RUN='46252582968',SOURCE_COMMIT='6e723937380e97c8404e0f789e9378f482b63ea7';
const run=process.env.GITHUB_RUN_ID,commit=process.env.GITHUB_SHA;
const hash=x=>crypto.createHash('sha256').update(typeof x==='string'?x:JSON.stringify(x)).digest('hex');
const zero='0'.repeat(64);
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const unit=v=>Array.isArray(v)&&v.length===384&&v.every(Number.isFinite)&&Math.abs(dot(v,v)-1)<.001;
const wrap=p=>({payload:p,sha256:hash(p)});
async function read(f){return JSON.parse(await fs.readFile(f,'utf8'));}
function unwrap(w){assert.equal(w.sha256,hash(w.payload));return w.payload;}
async function save(f,p){await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p)+'\n');}
async function files(dir){const out=[];for(const e of await fs.readdir(dir,{withFileTypes:true})){const p=path.join(dir,e.name);if(e.isDirectory())out.push(...await files(p));else if(e.name.endsWith('.json'))out.push(p);}return out.sort();}
function empty(){return {schema:'neuralmesh-episodic-memory-v1',encoder:lock.embedding,source_run:SOURCE_RUN,source_commit:SOURCE_COMMIT,records:[],root:zero};}
function validateContent(c){
 assert(typeof c.id==='string'&&c.id.length>0&&typeof c.text==='string'&&c.text.trim()&&unit(c.vector));
 if(c.kind==='observation'){
  const n=unwrap(c.packet);
  assert.equal(n.schema,'neuralmesh-routed-semantic-packet-v1');assert.deepEqual(n.model,lock[n.role]);
  assert.equal(c.id,n.request+':'+n.role);assert.equal(c.role,n.role);
  assert.equal(c.input_sha,n.input_sha);assert.equal(c.source.run,SOURCE_RUN);assert.equal(c.source.commit,SOURCE_COMMIT);
  assert(/^[a-f0-9]{64}$/.test(c.source.receipt_sha));assert(/^[a-f0-9]{64}$/.test(c.source.plan_sha));
  assert.equal(c.text,n.role==='generation'?c.request.text:n.text);
  assert.equal(n.status,n.role==='generation'?'unverified-generation':'model-observation');
 }else if(c.kind==='recall'){
  assert(c.id.startsWith('recall:')&&typeof c.source.run==='string'&&c.source.run!==SOURCE_RUN);
  assert(/^[a-f0-9]{64}$/.test(c.prior_root));assert(Array.isArray(c.rank)&&c.rank.length===30);
  assert(c.rank.every(x=>typeof x.id==='string'&&Number.isFinite(x.score)));
 }else if(c.kind==='episode'){
  assert(c.id.startsWith('episode:')&&typeof c.source.run==='string'&&typeof c.source.commit==='string');
  assert(/^[a-f0-9]{64}$/.test(c.prior_root));const p=unwrap(c.receipt);
  assert.equal(p.schema,'neuralmesh-autonomous-receipt-v1');assert.equal(p.run,c.source.run);assert.equal(p.commit,c.source.commit);assert.equal(p.prior_root,c.prior_root);
  assert.equal(c.id,'episode:'+p.run+':'+p.task);assert.equal(c.text,p.goal);
  assert(Array.isArray(p.outputs)&&p.outputs.length>0&&p.outputs.length<=2);
  for(const o of p.outputs){const n=unwrap(o.packet);assert(typeof n.request==='string'&&typeof n.text==='string');assert(n.role==='recall'||Object.hasOwn(lock,n.role));}
 }else if(c.kind==='runtime-episode'){
  const p=unwrap(c.receipt);
  assert.equal(p.schema,'neuralmesh-runtime-receipt-v1');assert.equal(c.id,'runtime:'+p.task.id);
  assert.equal(c.prior_root,p.prior_root);assert.deepEqual(c.vector,p.vector);
  assert.equal(c.text,p.task.clauses.map(q=>q.instruction??q.query).join('; '));
  assert(Array.isArray(p.outputs)&&p.outputs.length===p.task.clauses.length&&p.outputs.length>=1&&p.outputs.length<=4);
  for(const o of p.outputs){const n=unwrap(o.packet);assert(typeof n.text==='string'&&unit(o.vector));assert(n.role==='recall'||Object.hasOwn(lock,n.role)||Object.hasOwn(expandedLock,n.role));if(Object.hasOwn(expandedLock,n.role))assert.deepEqual(n.model,expandedLock[n.role]);}
 }else throw Error('unknown record kind');
}
function validate(s){
 assert.equal(s.schema,'neuralmesh-episodic-memory-v1');assert.deepEqual(s.encoder,lock.embedding);
 assert.equal(s.source_run,SOURCE_RUN);assert.equal(s.source_commit,SOURCE_COMMIT);
 let prev=zero;const ids=new Set();
 for(const r of s.records){validateContent(r.content);assert(!ids.has(r.content.id));ids.add(r.content.id);assert.equal(r.previous,prev);assert.equal(r.content_sha,hash(r.content));assert.equal(r.chain_sha,hash([prev,r.content_sha]));prev=r.chain_sha;}
 assert.equal(s.root,prev);return s;
}
function append(s,c){
 validateContent(c);const old=s.records.find(r=>r.content.id===c.id);
 if(old){assert.equal(old.content_sha,hash(c),'conflicting immutable record');return false;}
 const content_sha=hash(c),previous=s.root,chain_sha=hash([previous,content_sha]);s.records.push({content:c,content_sha,previous,chain_sha});s.root=chain_sha;return true;
}
function rank(s,v){assert(unit(v));return s.records.map(r=>({id:r.content.id,score:dot(r.content.vector,v)})).sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id));}
function invariants(s){
 const duplicate=structuredClone(s),first=duplicate.records[0].content,root=duplicate.root;
 assert.equal(append(duplicate,structuredClone(first)),false);assert.equal(duplicate.root,root);
 assert.throws(()=>append(duplicate,{...first,vector:first.vector.map(x=>-x)}), /conflicting immutable record/);
 const tampered=structuredClone(s);tampered.records[0].content.vector[0]+=.1;assert.throws(()=>validate(tampered));
 const reordered=structuredClone(s);[reordered.records[0],reordered.records[1]]=[reordered.records[1],reordered.records[0]];assert.throws(()=>validate(reordered));
 return {duplicate_idempotent:true,conflicting_id_rejected:true,tampering_rejected:true,reordering_rejected:true};
}
async function encoder(){
 const {pipeline,env}=await import('@huggingface/transformers');
 const m=lock.embedding;
 const actual=crypto.createHash('sha256').update(await fs.readFile(path.join('models',m.repo,m.file))).digest('hex');assert.equal(actual,m.sha256);
 env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath=path.resolve('models')+'/';
 return pipeline(m.task,m.repo,{device:'cpu',dtype:m.dtype,local_files_only:true});
}
async function encode(p,t){const v=(await p([t],{pooling:'mean',normalize:true})).tolist()[0];assert(unit(v));return v;}
export {validate,append,rank,invariants,hash,wrap,unwrap,unit};
if(process.argv[1] && import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href){
const [mode,a,b,c]=process.argv.slice(2);
if(mode==='import'){
 const ff=await files(a),findOne=name=>{const matches=ff.filter(f=>path.basename(f)===name);assert.equal(matches.length,1,name);return matches[0];};
 const planW=await read(findOne('plan.json')),plan=unwrap(planW),metrics=await read(findOne('metrics.json'));
 assert.equal(plan.run,SOURCE_RUN);assert.equal(plan.commit,SOURCE_COMMIT);assert.equal(plan.schema,'neuralmesh-routing-plan-v1');assert.deepEqual(plan.encoder,lock.embedding);
 assert(metrics.accepted&&metrics.top1===30&&metrics.calls===30&&metrics.exact_tasks===20);
 const s=empty(),p=await encoder();
 const receiptFiles=ff.filter(f=>/^task-\d\d\.json$/.test(path.basename(f)));assert.equal(receiptFiles.length,20);
 for(const t of plan.tasks){
  const w=await read(findOne(t.id+'.json')),r=unwrap(w);
  assert.equal(r.run,SOURCE_RUN);assert.equal(r.commit,SOURCE_COMMIT);assert.equal(r.task,t.id);assert.equal(r.plan_sha,planW.sha256);
  assert.deepEqual(r.executions.map(e=>[e.payload.request,e.payload.role]),t.requests.flatMap(q=>q.selected.map(role=>[q.request.id,role])));
  for(const packet of r.executions){
   const n=unwrap(packet),q=t.requests.find(x=>x.request.id===n.request).request;
   assert.deepEqual(n.model,lock[n.role]);assert(/^[a-f0-9]{64}$/.test(n.input_sha));if(n.role!=='vision')assert.equal(n.input_sha,hash(JSON.stringify(q.text)));
   const text=n.role==='generation'?q.text:n.text;
   assert(append(s,{id:n.request+':'+n.role,kind:'observation',role:n.role,text,vector:await encode(p,text),input_sha:n.input_sha,request:q,packet,source:{run:r.run,commit:r.commit,task:r.task,receipt_sha:w.sha256,plan_sha:planW.sha256}}));
  }
 }
 await p.dispose();assert.equal(s.records.length,30);validate(s);const tests=invariants(s);await save(b,s);console.log(JSON.stringify({records:s.records.length,root:s.root,source_run:SOURCE_RUN,tests}));
}else if(mode==='recall'){
 const s=validate(await read(a));assert.equal(s.records.length,30);const queries=await read('memory-queries.json'),q=queries.find(x=>x.id===b);assert(q);
 const pipe=await encoder(),v=await encode(pipe,q.text);await pipe.dispose();const ranked=rank(s,v);
 const event={id:'recall:'+run+':'+q.id,kind:'recall',text:q.text,vector:v,query:q.id,prior_root:s.root,rank:ranked,source:{run,commit}};
 await save(c,wrap(event));console.log(JSON.stringify({query:q.id,root:s.root,top3:ranked.slice(0,3)}));
}else if(mode==='evaluate'){
 const s=validate(await read(a));assert.equal(s.records.length,30);const old=structuredClone(s),queries=await read('memory-queries.json'),truth=await read('memory-truth.json');
 const ff=await files(b);assert.equal(ff.length,20);const events=[];
 for(const f of ff){const p=unwrap(await read(f));validateContent(p);assert.equal(p.source.run,run);assert.equal(p.source.commit,commit);assert.equal(p.prior_root,s.root);assert.equal(p.id,'recall:'+run+':'+p.query);assert.equal(p.text,queries.find(q=>q.id===p.query).text);assert.deepEqual(p.rank,rank(s,p.vector));events.push(p);}
 events.sort((a,b)=>a.query.localeCompare(b.query));assert.deepEqual(events.map(e=>e.query),queries.map(q=>q.id));
 let top1=0,top3=0;const families={},details=[];
 for(const e of events){const target=old.records.find(r=>r.content.packet.payload.request===truth[e.query]).content;const equivalent=old.records.filter(r=>r.content.id===target.id||(target.role==='vision'&&r.content.role==='vision'&&r.content.input_sha===target.input_sha)).map(r=>r.content.id);
 const place=e.rank.findIndex(x=>equivalent.includes(x.id))+1;assert(place>0);top1+=Number(place===1);top3+=Number(place<=3);
 families[target.role]=(families[target.role]||0)+Number(place<=3);details.push({query:e.query,target:target.id,rank:place,top:e.rank[0].id});
 assert(append(s,e));}
 assert.equal(s.records.length,50);assert.deepEqual(s.records.slice(0,30),old.records);validate(s);
 const tests=invariants(s),accepted=top1>=16&&top3>=18&&Object.keys(families).length===5&&Object.values(families).every(v=>v>=3);
 await save(path.join(c,'snapshot-v2.json'),s);
 const metrics={schema:'neuralmesh-memory-proof-v1',accepted,source_run:SOURCE_RUN,restore_run:run,prior_root:old.root,root:s.root,restored:30,appended:20,records:50,readers:20,top1,top3,per_family_top3:families,tests,unchanged_prefix:true,details};
 await save(path.join(c,'metrics.json'),metrics);console.log(JSON.stringify(metrics,null,2));
}else if(mode==='verify'){
 const s=validate(await read(a));assert.equal(s.records.length,Number(b));if(s.records.length===50){const prior=validate(await read(c));assert.deepEqual(s.records.slice(0,30),prior.records);assert(s.records.slice(30).every(r=>r.content.prior_root===prior.root));}console.log(JSON.stringify({records:s.records.length,root:s.root,tests:invariants(s)}));
}else throw Error('unknown mode');

}
