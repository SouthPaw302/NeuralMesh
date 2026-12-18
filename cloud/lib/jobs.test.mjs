import test from 'node:test';
import assert from 'node:assert/strict';
import handler, {repoJob} from '../api/jobs.mjs';
const base='b'.repeat(40), repo='GodRender';
const body={repo,op:'check',base};
function mock(overrides={}) {
  const sent=[];
  const api=async(url,init)=>{
    const path=new URL(url).pathname.split('/').slice(4).join('/');
    assert.equal(init.redirect,'error');
    if (init.method==='POST') sent.push([path,JSON.parse(init.body)]);
    if(overrides[path] === 'timeout')throw Error('test secret');
    const data=Object.hasOwn(overrides,path)?overrides[path]:
      path===''?{full_name:'SouthPaw302/'+repo,owner:{type:'User',id:103312472},default_branch:'main'}:
      path==='branches/main'?{commit:{sha:base}}:
      path.endsWith('/dispatches')?{workflow_run_id:123}:
      {state:'active',path:'.github/workflows/'+path.split('/').at(-1)};
    return Response.json(data,{status:data===null?404:200});
  };
  return {sent,call:request=>repoJob(request,'fake-token',api,'')};
}
test('inspect is read only', async()=>{
  const m=mock();
  assert.deepEqual((await m.call({repo,op:'inspect'})).operations,['check','score-fixture']);
  assert.equal(m.sent.length,0);
});
test('fixed dispatch and no input forwarding',async()=>{
  const m=mock();
  assert.equal((await m.call({...body,op:'score-fixture'})).run,123);
  assert.deepEqual(m.sent,[['actions/workflows/godrender-score-specialist.yml/dispatches',
    {ref:'main',inputs:{fixture:true}}]]);
});
test('all current owner repositories can use the common route without a public inventory',async()=>{
  for(const name of ['Example','NeuralMesh','LibertyDJ','Libertas0']){
    const m=mock({'':{full_name:'SouthPaw302/'+name,owner:{type:'User',id:103312472},default_branch:'main'}});
    assert.equal((await m.call({...body,repo:name})).status,'submitted');
    assert.equal(m.sent[0][0],'actions/workflows/agent-check.yml/dispatches');
  }
});
test('reject wrong owner, stale ref, missing workflow and empty repo',async()=>{
  for(const config of [{'':{owner:{id:1},full_name:'SouthPaw302/GodRender'}},
    {'branches/main':null},{'branches/main':{commit:{sha:'a'.repeat(40)}}},
    {'actions/workflows/agent-check.yml':null}]){
    const m=mock(config);await assert.rejects(m.call(body));assert.equal(m.sent.length,0);
  }
});
test('deny untrusted fields, paths and operations',async()=>{
  const m=mock();
  for(const change of [{repo:'../repo'},{repo:'a/b'},{inputs:{fixture:false}},{ref:'dev'},
    {op:'render'},{op:'sync-soak'},{op:'__proto__'},{op:'status',run:5}])
    await assert.rejects(m.call({...body,...change}));
  assert.equal(m.sent.length,0);
});
test('uncertain dispatch never retries',async()=>{
  const m=mock({'actions/workflows/agent-check.yml/dispatches':'timeout'});
  await assert.rejects(m.call(body),/dispatch-unconfirmed/);
  assert.equal(m.sent.length,1);
});
test('receipt only for approved routes',async()=>{
  const result={id:123,event:'workflow_dispatch',head_branch:'main',head_sha:base,
    path:'.github/workflows/agent-check.yml',conclusion:'success'};
  const read=run=>mock({'actions/runs/123':run}).call({repo,op:'status',run:123});
  assert.equal((await read(result)).status,'success');
  await assert.rejects(read({...result,path:'.github/workflows/other.yml'}));
});
test('owner HTTP boundary fails closed for project tokens and previews',async()=>{
  const env={...process.env};
  try {
    process.env.NEURALMESH_ACCESS_TOKEN='x'.repeat(30);
    const res={setHeader(){},status(n){this.code=n;return this},json(){return this.code}};
    const req={headers:{authorization:'Bearer project'},method:'POST',body};
    process.env.VERCEL_ENV='preview';
    assert.equal(await handler(req,res),403);
    delete process.env.VERCEL_ENV;
    assert.equal(await handler(req,res),401);
    req.headers.authorization='Bearer '+process.env.NEURALMESH_ACCESS_TOKEN;
    delete process.env.NEURALMESH_GITHUB_TOKEN;
    delete process.env.NEURALMESH_JOBS_TOKEN;
    assert.equal(await handler(req,res),503);
  } finally {process.env=env}
});

import {prepare,verify} from './repo-snapshot.mjs';
import {createHash} from 'node:crypto';
const secret='a'.repeat(64);
const path='private project';
const entry=Buffer.concat([Buffer.from('40000 '+path+'\0'),Buffer.alloc(20,0xab)]);
const digest=createHash('sha1').update('tree '+entry.length+'\0').update(entry).digest('hex');
const tree={truncated:false,sha:digest,tree:[{mode:'040000',path,sha:'ab'.repeat(20)}]};
test('root tree matches Git encoding, wrong key, ID and hash rejected',()=>{
  const x=prepare(secret,repo,base,tree);
  verify(secret,x.id,x.capsule);
  assert.throws(()=>verify('c'.repeat(64),x.id,x.capsule));
  assert.throws(()=>verify(secret,'0'.repeat(32),x.capsule));
  assert.throws(()=>verify(secret,x.id,x.capsule.slice(0,-5)));
  const bad=prepare(secret,repo,base,{...tree,sha:base});
  assert.throws(()=>verify(secret,bad.id,bad.capsule));
  assert.throws(()=>prepare(secret,repo,base,{...tree,truncated:true}));
});
test('repository without adapter can verify encrypted snapshot and poll its own status',async()=>{
  let post;
  const transport=async(url,opts)=>{
    if(url.endsWith('/branches/main'))return Response.json({commit:{sha:base}});
    if(url.endsWith('/git/commits/'+base))return Response.json({sha:base,tree:{sha:digest}});
    if(url.endsWith('/git/trees/'+digest))return Response.json(tree);
    if(url.endsWith('/actions/runs/42'))return Response.json({id:42,event:'workflow_dispatch',
      head_branch:'main',path:'.github/workflows/repository-snapshot.yml',conclusion:'success',
      display_title:'Snapshot '+post.inputs.id});
    if(opts.method==='POST'){
      assert.equal(url,'https://api.github.com/repos/SouthPaw302/NeuralMesh/actions/workflows/repository-snapshot.yml/dispatches');
      assert.equal(opts.body.includes(path),false);
      post=JSON.parse(opts.body);
      return Response.json({workflow_run_id:42});
    }
    return Response.json({full_name:'SouthPaw302/'+repo,owner:{type:'User',id:103312472},default_branch:'main'});
  };
  const job=x=>repoJob(x,'fake-token',transport,secret);
  assert.equal((await job({repo,op:'snapshot',base})).run,42);
  verify(secret,post.inputs.id,post.inputs.capsule);
  assert.equal((await job({repo,op:'snapshot-status',run:42,base})).status,'success');
  await assert.rejects(job({repo,op:'snapshot-status',run:42,base:'c'.repeat(40)}));
});
