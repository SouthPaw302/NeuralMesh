import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {Store,work,taskInput,read} from './operational-runtime.mjs';
import {lock,loadModel,encode} from './cognitive-router.mjs';
import {expandedLock} from './expanded-specialists.mjs';
import {verify as verifyLearning,classify,update} from './continuous-learning.mjs';
import {verify as verifyCatalog,search} from './memory-consolidation.mjs';
import {makePlan,normalizeResourceTask,executeJob} from './resource-allocation.mjs';
import {execute,aggregate,validateCase} from './distributed-reasoning.mjs';
import {activePolicy,executePolicy} from './controlled-improvement.mjs';
import {ToolGateway,listTools} from './tool-gateway.mjs';
import {unwrap,hash} from './experiential-memory.mjs';
const exec=promisify(execFile),[db='local.db',portArg='8765']=process.argv.slice(2),port=Number(portArg),token=process.env.NEURALMESH_TOKEN;
assert(token&&token.length>=24,'NEURALMESH_TOKEN must be at least 24 characters');assert(Number.isInteger(port)&&port>=1&&port<=65535);
const models={...lock,...expandedLock},roles=Object.keys(models),store=new Store(db),source=await read('memory/expanded-state-v2.json');
try{store.read();}catch(e){if(e.status!==409)throw e;store.restore(source);}
const accepted=await read('evidence/stage16/generation-2.json');verifyLearning(accepted);
const catalog=await read('evidence/stage15/catalog.json');await verifyCatalog(catalog);
const policy=await read('evidence/stage14/policy.json'),decision=await read('evidence/stage19/decision.json');
const selectedPolicy=activePolicy(decision,'99265f9212837f9f95240e5cf4acf831632b937534c0c9ed045506d12c17a493');
assert.equal(decision.payload.parent,policy.sha256);
const candidateFile=db+'.learning.json',batchFile=db+'.batch.json';
let candidate=accepted;try{candidate=await read(candidateFile);verifyLearning(candidate);assert.deepEqual(candidate.payload.events.slice(0,accepted.payload.events.length),accepted.payload.events);}catch(e){if(e.code!=='ENOENT')throw e;}
const gateway=process.env.NEURALMESH_ENABLE_TOOLS==='1'?new ToolGateway({runtimeDb:db,auditDb:db+'.tools.sqlite',enabled:true}):null;
let busy=null,encoderPromise=null,lastBatch=null;
try{lastBatch=await read(batchFile);}catch(e){if(e.code!=='ENOENT')throw e;}
async function encoder(){if(!encoderPromise)encoderPromise=(async()=>{if(process.env.RUNTIME_FETCH_MODELS==='1')await exec('python',['models.py','download','--role','embedding','--lock','verified-model-lock.json'],{timeout:180000,maxBuffer:2000000});return loadModel('embedding');})().catch(e=>{encoderPromise=null;throw e;});return encoderPromise;}
const vector=async text=>encode(await encoder(),text);
const fail=(status,message)=>Object.assign(new Error(message),{status});
const req=(ok,msg)=>{if(!ok)throw fail(400,msg);};
const clean=(s,n)=>typeof s==='string'&&s.trim()&&s.length<=n;
async function exclusive(label,fn){if(busy)throw fail(409,'operation already running');busy=label;try{return await fn();}finally{busy=null;}}
async function atomic(file,value){const tmp=file+'.'+crypto.randomUUID()+'.tmp';await fs.writeFile(tmp,JSON.stringify(value)+'\n',{mode:0o600});await fs.rename(tmp,file);}
function taskView(s,j){const rec=j.status==='completed'?s.memory.records.find(r=>r.content.id==='runtime:'+j.task.id):null;return {id:j.task.id,status:j.status,deliveries:j.deliveries,roles:j.task.clauses.map(c=>c.specialist??c.recall??'legacy-auto'),result:rec?.content.receipt.payload.outputs.map(o=>{const p=unwrap(o.packet);return {role:p.role,text:p.text,status:p.status,native:p.native,record_id:p.record_id};})??null};}
function summary(){const s=store.read();return {status:'ok',busy,records:s.memory.records.length,root:s.memory.root,originalRecords:source.memory.records.length,models:roles.map(role=>({role,bytes:models[role].bytes??Object.values(models[role].artifacts).reduce((n,x)=>n+x.bytes,0)})),catalogEntries:catalog.payload.items.length,catalogScope:'committed source catalog; live results available through queue recall',learning:{acceptedEvents:accepted.payload.events.length,candidateEvents:candidate.payload.events.length,acceptedSha:accepted.sha256,candidateSha:candidate.sha256},policy:selectedPolicy,toolsEnabled:Boolean(gateway),jobs:s.jobs.map(j=>({id:j.task.id,status:j.status,roles:j.task.clauses.map(c=>c.specialist??c.recall??'legacy-auto')})).reverse().slice(0,60),lastBatch:lastBatch?{jobs:lastBatch.plan.payload.allocation.jobs.length,tasks:lastBatch.receipts.reduce((n,r)=>n+r.payload.outputs.length,0)}:null};}
async function routeClause(q){
 req(q&&typeof q==='object','invalid clause');
 if(q.recall)return q;
 req(clean(q.instruction,500),'instruction required');
 const hasImage=Object.hasOwn(q,'image'),hasAudio=Object.hasOwn(q,'audio');
 req(!(hasImage&&hasAudio)&&!(Object.hasOwn(q,'text')&&(hasImage||hasAudio)),'supply exactly one input');
 const mediaRole=hasImage?'vision':hasAudio?'audio':null;
 req(!mediaRole||!q.specialist||q.specialist===mediaRole,'specialist modality mismatch');
 const role=q.specialist??mediaRole??classify(accepted,await vector(q.instruction));
 req(roles.includes(role),'invalid specialist');
 return {...q,specialist:role};
}
async function submit(t){req(t&&Array.isArray(t.clauses)&&t.clauses.length>=1&&t.clauses.length<=4,'invalid clauses');const clauses=[];for(const q of t.clauses)clauses.push(await routeClause(q));return store.submit(taskInput({id:t.id,clauses}));}
async function runOne(){const t=store.claim();if(!t)return {claimed:false};try{const r=await work(t);const j=store.finish(t,r);return taskView(store.read(),store.read().jobs.find(x=>x.task.id===j.id));}catch(e){store.reject(t);throw e;}}
async function planBatch(b){req(Array.isArray(b.tasks)&&b.tasks.length>=1&&b.tasks.length<=20,'batch requires 1–20 tasks');const rows=[];for(const q of b.tasks){req(clean(q.instruction,500),'instruction required');const v=await vector(q.instruction),role=classify(accepted,v);rows.push({role,vector:v,task:normalizeResourceTask(q,role)});}const limits=b.limits??{workers:20,totalBytes:5000000000,jobBytes:2000000000,workUnits:4096,batch:2};return makePlan(rows,accepted,limits);}
async function body(req){let bytes=0;const chunks=[];for await(const c of req){bytes+=c.length;if(bytes>1500000)throw fail(413,'body too large');chunks.push(c);}try{return JSON.parse(Buffer.concat(chunks).toString('utf8'));}catch{throw fail(400,'invalid JSON');}}
const staticFiles={'/':['studio/index.html','text/html; charset=utf-8'],'/studio.js':['studio/studio.js','text/javascript; charset=utf-8'],'/studio.css':['studio/studio.css','text/css; charset=utf-8'],'/cabin-view.webp':['../cloud/public/cabin-view.webp','image/webp']};
const server=http.createServer(async(request,response)=>{
 const send=(status,data,type='application/json; charset=utf-8')=>{response.writeHead(status,{'content-type':type,'cache-control':'no-store','x-content-type-options':'nosniff','referrer-policy':'no-referrer','content-security-policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"});response.end(type.startsWith('application/json')?JSON.stringify(data):data);};
 try{
  const host=request.headers.host;if(!['127.0.0.1:'+port,'localhost:'+port].includes(host)){send(403,{error:'invalid host'});return;}
  const origin=request.headers.origin;if(origin&&origin!=='http://'+host){send(403,{error:'invalid origin'});return;}
  const u=new URL(request.url,'http://'+host),method=request.method;
  if(method==='GET'&&Object.hasOwn(staticFiles,u.pathname)){const [f,type]=staticFiles[u.pathname];send(200,await fs.readFile(f),type);return;}
  const a=Buffer.from(request.headers.authorization??''),b=Buffer.from('Bearer '+token);
  if(a.length!==b.length||!crypto.timingSafeEqual(a,b)){send(401,{error:'unauthorized'});return;}
  if(method==='GET'&&u.pathname==='/api/status'){send(200,summary());return;}
  if(method==='GET'&&/^\/api\/tasks\/[A-Za-z0-9_-]+$/.test(u.pathname)){const s=store.read(),j=s.jobs.find(x=>x.task.id===u.pathname.slice(11));if(!j)throw fail(404,'not found');send(200,taskView(s,j));return;}
  if(method==='GET'&&u.pathname==='/api/tools'){if(!gateway)throw fail(404,'tools disabled');send(200,{tools:listTools()});return;}
  if(method!=='POST'){send(404,{error:'not found'});return;}
  const q=await body(request);
  if(u.pathname==='/api/tasks')send(202,await exclusive('routing',()=>submit(q)));
  else if(u.pathname==='/api/run')send(200,await exclusive('inference',runOne));
  else if(u.pathname==='/api/memory')send(200,await exclusive('memory search',async()=>{req(clean(q.query,1000),'query required');req(['episodic','semantic','procedural','all'].includes(q.layer),'invalid layer');req(!q.role||(q.layer==='semantic'&&roles.includes(q.role)),'invalid role');const v=await vector(q.query),r=search(catalog,v,{layer:q.layer==='all'?undefined:q.layer,role:q.role||undefined});return {...r,hits:r.hits.map(h=>{const item=catalog.payload.items.find(i=>i.id===h.id);const x=item.variants[h.variant];return {...h,layer:item.layer,role:item.role,text:x.text,status:x.status,sources:x.sources};})};}));
  else if(u.pathname==='/api/feedback')send(200,await exclusive('candidate learning',async()=>{req(clean(q.text,1000)&&roles.includes(q.role)&&typeof q.id==='string'&&/^[A-Za-z0-9_-]{1,80}$/.test(q.id),'invalid feedback');req(candidate.payload.events.length<200,'candidate capacity');const v=await vector(q.text),prior=classify(candidate,v),old=candidate.payload.events.find(e=>e.payload.feedback.id===q.id),generation=old?.payload.feedback.generation??(candidate.payload.events.at(-1).payload.feedback.generation+1);const next=update(candidate,{id:q.id,text:q.text,role:q.role,generation,vector:v});await atomic(candidateFile,next);candidate=next;return {prior,prediction:classify(candidate,v),events:candidate.payload.events.length,acceptedSha:accepted.sha256,candidateSha:candidate.sha256};}));
  else if(u.pathname==='/api/plan')send(200,await exclusive('resource planning',async()=>{const w=await planBatch(q);return {allocation:w.payload.allocation,roles:w.payload.rows.map(r=>({id:r.task.id,role:r.role})),sha:w.sha256};}));
  else if(u.pathname==='/api/batch')send(200,await exclusive('grouped inference',async()=>{const plan=await planBatch(q),receipts=[];for(const j of plan.payload.allocation.jobs)receipts.push(await executeJob(plan,accepted,j.id));const value={plan,receipts};await atomic(batchFile,value);lastBatch=value;return {allocation:plan.payload.allocation,receipts:receipts.map(r=>({job:r.payload.job,role:r.payload.role,model_loads:r.payload.model_loads,peak_rss_kib:r.payload.peak_rss_kib,outputs:r.payload.outputs}))};}));
  else if(u.pathname==='/api/graph')send(200,await exclusive('distributed graph',async()=>{const c=validateCase(q),packets={};for(const role of ['translation','reasoning','math','coding'])packets[role]=await execute(c,role,packets);return unwrap(aggregate(c,packets));}));
  else if(u.pathname==='/api/qa')send(200,await exclusive('policy QA',async()=>{req(clean(q.context,2000)&&clean(q.question,1000)&&['en','es'].includes(q.language),'invalid QA input');const c={id:crypto.randomUUID(),context:q.context,question:q.question,language:q.language};const chosen=q.rollback===true?'baseline':selectedPolicy;const output=await executePolicy(c,policy,chosen);return {policy:chosen,...output};}));
  else if(u.pathname==='/api/tools'){if(!gateway)throw fail(404,'tools disabled');const r=await exclusive('tool invocation',()=>gateway.call(q));send(r.payload.status==='denied'?403:r.payload.status==='error'?502:200,r);}
  else send(404,{error:'not found'});
 }catch(e){console.error('Studio operation failed:',e.message);send(e.status??(e.code==='call_cap'?429:e.code==='conflicting_id'||e.code==='pending_id'?409:400),{error:e.status?e.message:'operation failed; see local server log'});}
});
server.requestTimeout=30000;server.headersTimeout=10000;server.listen(port,'127.0.0.1',()=>console.log(JSON.stringify({studio:'ready',url:'http://127.0.0.1:'+port})));
for(const sig of ['SIGINT','SIGTERM'])process.on(sig,()=>server.close(async()=>{if(encoderPromise)try{await (await encoderPromise).dispose();}catch{}gateway?.close();store.close();process.exit(0);}));
