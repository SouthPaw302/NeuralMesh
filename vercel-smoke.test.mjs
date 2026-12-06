import test from 'node:test';
import assert from 'node:assert/strict';
import handler from './api/mesh.js';
import {seal} from './cloud/lib/protocol.mjs';
import {browserHint,compareBrowserHint} from './cloud/lib/browser-route-hint.mjs';
function request(headers={},query={health:'1'}){const res={code:null,body:null,setHeader(){},status(code){this.code=code;return this;},json(body){this.body=body;return this;}};return handler({method:'GET',headers,query},res).then(()=>res);}
test('root Vercel API fails closed without credentials',async()=>{delete process.env.NEURALMESH_ACCESS_TOKEN;const r=await request();assert.equal(r.code,503);assert.match(r.body.error,/not configured/);});
test('root Vercel API rejects unauthenticated calls',async()=>{process.env.NEURALMESH_ACCESS_TOKEN='test-token-not-for-production-123';const r=await request();assert.equal(r.code,401);delete process.env.NEURALMESH_ACCESS_TOKEN;});

function zipResult(answer,key,kind){
 const name=Buffer.from('response.txt'),data=Buffer.from(seal(answer,key,answer.id,kind));
 const local=Buffer.alloc(30),central=Buffer.alloc(46),end=Buffer.alloc(22);
 local.writeUInt32LE(0x04034b50);local.writeUInt16LE(name.length,26);
 central.writeUInt32LE(0x02014b50);central.writeUInt32LE(data.length,20);central.writeUInt32LE(data.length,24);central.writeUInt16LE(name.length,28);
 end.writeUInt32LE(0x06054b50);end.writeUInt16LE(1,10);end.writeUInt32LE(30+name.length+data.length,16);
 return Buffer.concat([local,name,data,central,name,end]);
}

test('poll matched runs directly, show the independent result early, and prefer the final result',async t=>{
 const id='01234567-0123-4123-8123-0123456789ab',sha='a'.repeat(40),key=Buffer.alloc(32,11);
 const password='offline-test-owner-token-123';
 const env={NEURALMESH_ACCESS_TOKEN:password,NEURALMESH_BRIDGE_KEY:key.toString('hex'),NEURALMESH_GITHUB_TOKEN:'mock-only'};
 const saved=Object.fromEntries(Object.keys(env).map(k=>[k,process.env[k]]));
 Object.assign(process.env,env);
 t.after(()=>{for(const [k,v] of Object.entries(saved)){if(v===undefined)delete process.env[k];else process.env[k]=v;}});
 const headers={authorization:'Bearer '+password};
 const run={id:101,display_title:'NeuralMesh chat '+id,head_sha:sha,head_branch:'main',event:'workflow_dispatch',path:'.github/workflows/stage21-chat.yml',status:'in_progress'};
 const identity={id,runId:'101',commit:sha,quality:[]};
 const preview={...identity,origin:'independent-cortex',output:'Independent result'};
 const final={...identity,origin:'assisted-cortex',output:'Final result'};
 const artifacts=[{id:201,name:'mesh-preview-'+id},{id:202,name:'mesh-chat-'+id}];
 const calls=[];
 t.mock.method(globalThis,'fetch',async url=>{
  const u=new URL(url);calls.push(u.pathname+u.search);
  if(u.pathname.endsWith('/stage21-chat.yml/runs'))return Response.json({workflow_runs:u.searchParams.get('page')==='1'?Array.from({length:100},()=>({display_title:'other'})):[run]});
  if(u.pathname.endsWith('/runs/101'))return Response.json(run);
  if(u.pathname.endsWith('/runs/101/artifacts'))return Response.json({artifacts:run.conclusion==='success'?artifacts:artifacts.slice(0,1)});
  if(u.pathname.endsWith('/artifacts/201/zip'))return Response.redirect('https://example.invalid/preview',302);
  if(u.pathname.endsWith('/artifacts/202/zip'))return Response.redirect('https://example.invalid/final',302);
  if(u.pathname==='/preview')return new Response(zipResult(preview,key,'response-preview'));
  if(u.pathname==='/final')return new Response(zipResult(final,key,'response'));
  throw Error('Unexpected request');
 });
 const early=await request(headers,{id});
 assert.deepEqual(early.body.preview,preview);
 assert(!early.body.answer);
 assert(calls.some(x=>x.includes('page=2')));
 calls.length=0;
 await request(headers,{id,runId:'101',skipPreview:'1'});
 assert.equal(calls.length,1);
 assert.match(calls[0],/\/actions\/runs\/101$/);
 run.status='completed';run.conclusion='success';
 assert.deepEqual((await request(headers,{id,runId:'101',skipPreview:'1'})).body.answer,final);
 final.commit='b'.repeat(40);
 assert.equal((await request(headers,{id,runId:'101',skipPreview:'1'})).code,503);
 final.commit=sha;
 run.conclusion='failure';
 assert.deepEqual((await request(headers,{id,runId:'101',skipPreview:'1'})).body.answer,preview);
 run.path='.github/workflows/something-else.yml';
 assert.equal((await request(headers,{id,runId:'101'})).body.status,'awaiting-run');
});

test('concurrent duplicate submissions share one GitHub dispatch',async t=>{
 const env={NEURALMESH_ACCESS_TOKEN:'offline-test-owner-token-123',NEURALMESH_BRIDGE_KEY:'b'.repeat(64),NEURALMESH_GITHUB_TOKEN:'mock-only'};
 const saved=Object.fromEntries(Object.keys(env).map(key=>[key,process.env[key]]));
 Object.assign(process.env,env);
 t.after(()=>{for(const [key,value] of Object.entries(saved)){if(value===undefined)delete process.env[key];else process.env[key]=value;}});
 let dispatches=0;
 t.mock.method(globalThis,'fetch',async url=>{
  if(new URL(url).pathname.endsWith('/dispatches')){dispatches++;return new Response(null,{status:204});}
  return Response.json({workflow_runs:[]});
 });
 const clientRequestId='10cc10cc-6d3d-4e6d-8c61-508e77961dba';
 async function submit(){
  const res={setHeader(){},status(code){this.code=code;return this;},json(payload){this.body=payload;return this;}};
  await handler({method:'POST',headers:{authorization:'Bearer '+env.NEURALMESH_ACCESS_TOKEN},body:{mode:'auto',message:'Synthetic chat',context:'',history:[],clientRequestId}},res);
  return res;
 }
 const results=await Promise.all([submit(),submit()]);
 assert.equal(dispatches,1);
 for(const response of results){
  assert.equal(response.code,202);
  assert.equal(response.body.id,clientRequestId);
 }
});

test('the optional routing comparison ignores stale checkpoints and private contexts',()=>{
 const revision='a'.repeat(40),sha256='b'.repeat(64);
 const hint={version:1,role:'coding',revision,checkpoint:sha256};
 const q={mode:'auto',history:[],browserHint:{...hint,vector:[1]}};
 assert.deepEqual(browserHint(q),hint);
 assert.equal(compareBrowserHint(q,{revision},{sha256},'coding'),'agreed');
 assert.equal(compareBrowserHint(q,{revision},{sha256},'generation'),'disagreed');
 assert.equal(compareBrowserHint(q,{revision:'c'.repeat(40)},{sha256},'coding'),'stale-checkpoint');
 assert.equal(compareBrowserHint({...q,context:'private context'},{revision},{sha256},'coding'),null);
 assert.equal(browserHint({...q,browserHint:{...hint,role:'vision'}}),null);
});

test('candidate preview dispatches to its pinned revision and validates real job metadata',async t=>{
 const id='01234567-0123-4123-8123-0123456789ab',sha='a'.repeat(40),ref='stage25/operational-mesh',secret=Buffer.alloc(32,11).toString('hex');
 const env={NEURALMESH_ACCESS_TOKEN:'offline-test-owner-token-123',NEURALMESH_BRIDGE_KEY:secret,NEURALMESH_GITHUB_TOKEN:'mock-only',VERCEL_ENV:'preview',VERCEL_GIT_COMMIT_REF:ref,VERCEL_GIT_COMMIT_SHA:sha};
 const saved=Object.fromEntries(Object.keys(env).map(k=>[k,process.env[k]]));
 Object.assign(process.env,env);
 t.after(()=>{for(const [key,value] of Object.entries(saved)){if(value===undefined)delete process.env[key];else process.env[key]=value;}});
 const headers={authorization:'Bearer '+env.NEURALMESH_ACCESS_TOKEN};
 const run={id:12,run_attempt:2,head_branch:ref,head_sha:sha,event:'workflow_dispatch',path:'.github/workflows/stage21-chat.yml',display_title:'NeuralMesh chat '+id,status:'in_progress'};
 let dispatched;
 t.mock.method(globalThis,'fetch',async (url,options)=>{
  const path=new URL(url).pathname;
  if(path.endsWith('/dispatches')){dispatched=JSON.parse(options.body);return new Response(null,{status:204});}
  if(path.endsWith('/runs/12'))return Response.json(run);
  if(path.endsWith('/attempts/2/jobs'))return Response.json({jobs:[
   {name:'Mesh worker 2 / worker-00',status:'in_progress'},
   {name:'mesh-plan',status:'completed',conclusion:'success'},
   {name:'mesh-review',status:'completed',conclusion:'skipped'}
  ]});
  throw Error('Unexpected request: '+path);
 });
 const post=async body=>{
  const res={setHeader(){},status(code){this.code=code;return this;},json(payload){this.body=payload;return this;}};
  await handler({method:'POST',headers,body},res);return res;
 };
 assert.equal((await post({mode:'auto',message:'Compare queues.',context:'',history:[],expectedCommit:'untrusted'})).code,202);
 assert.equal(dispatched.ref,ref);
 const {open}=await import('./cloud/lib/protocol.mjs');
 assert.equal(open(dispatched.inputs.envelope,Buffer.from(secret,'hex'),dispatched.inputs.request_id,'request').expectedCommit,sha);
 const observed=await request(headers,{id,runId:'12',skipPreview:'1',activity:'1'});
 assert.deepEqual(observed.body.activity,{running:1,finished:1,queued:0,retryJobs:1});
 run.head_sha='b'.repeat(40);
 assert.equal((await request(headers,{id,runId:'12'})).body.status,'awaiting-run');
 assert.equal((await post({mode:'knowledge',message:'Second Brain: remember: fixture',context:'',history:[]})).code,409);
});
