import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {authorizeProject,projectConfig,projectConfigForCaller,scopedId,projectTask} from './project-policy.mjs';
import {validate,open} from './protocol.mjs';
import connect from '../../api/connect.js';
const token='a'.repeat(40),other='b'.repeat(40),digest=s=>createHash('sha256').update(s).digest('hex'),secret=Buffer.alloc(32,7),id='01234567-0123-4123-8123-0123456789ab';
const cfg={alpha:digest(token),beta:digest(other)};
test('separate hashed project credentials and isolated opaque IDs',()=>{
 const map=projectConfig(JSON.stringify(cfg));assert(authorizeProject(map,'alpha','Bearer '+token));assert(!authorizeProject(map,'beta','Bearer '+token));
 assert.throws(()=>projectConfig(JSON.stringify({alpha:digest(token),beta:digest(token)})));
 assert.notEqual(scopedId('alpha',id,secret),scopedId('beta',id,secret));assert.equal(scopedId('alpha',id,secret),scopedId('alpha',id,secret));
});
test('standalone keys preserve legacy entries and reject credential overlap',()=>{
 const earth='c'.repeat(40),slot='NEURALMESH_PROJECT_KEY_EARTH_OBSERVATORY';
 const env={NEURALMESH_PROJECT_KEYS:JSON.stringify(cfg),[slot]:digest(earth)};
 assert(authorizeProject(projectConfigForCaller(env,'earth-observatory'),'earth-observatory','Bearer '+earth));
 assert(!authorizeProject(projectConfigForCaller(env,'earth-observatory'),'earth-observatory','Bearer '+token));
 assert(authorizeProject(projectConfigForCaller(env,'alpha'),'alpha','Bearer '+token));
 assert(!authorizeProject(projectConfigForCaller(env,'unknown'),'unknown','Bearer '+earth));
 assert(authorizeProject(projectConfigForCaller({[slot]:digest(earth)},'earth-observatory'),'earth-observatory','Bearer '+earth));
 assert.equal(projectConfigForCaller({},'earth-observatory'),null);
 assert.throws(()=>projectConfigForCaller({...env,[slot]:digest(token)},'earth-observatory'));
 assert.throws(()=>projectConfigForCaller({...env,NEURALMESH_PROJECT_KEY_ANOTHER:digest(earth)},'earth-observatory'));
 assert.throws(()=>projectConfigForCaller({...env,[slot]:'invalid'},'earth-observatory'));
 assert(authorizeProject(projectConfigForCaller({...env,[slot]:'invalid'},'beta'),'beta','Bearer '+other));
 const existing=projectConfigForCaller({...env,NEURALMESH_PROJECT_KEY_ALPHA:digest('d'.repeat(40))},'alpha');
 assert(authorizeProject(existing,'alpha','Bearer '+token));
 assert(!authorizeProject(existing,'alpha','Bearer '+'d'.repeat(40)));
});
test('only stateless inference allowed; owner features cannot be injected',()=>{
 const base={version:1,id,message:'Explain the result',context:'',history:[]};
 const q=projectTask('alpha',base);assert.equal(q.recordExperience,false);assert.equal(validate({...q,id}).externalProject,'alpha');
 for(const change of [{mode:'knowledge'},{message:'Second Brain: graph'},{message:'remember: secret'},{recordExperience:true},{externalProject:'beta'},{memory:[]},{kind:'distributed-benchmark'},{feedback:[]},{expectedCommit:'a'.repeat(40)},{version:2}])assert.throws(()=>projectTask('alpha',{...base,...change}));
 assert.throws(()=>validate({...q,id,recordExperience:true}));
});
test('project endpoint submits encrypted scoped requests and rejects cross-project polls',async t=>{
 const earth='c'.repeat(40);
 const env={NEURALMESH_PROJECT_KEY_EARTH_OBSERVATORY:digest(earth),NEURALMESH_PROJECT_KEYS:JSON.stringify(cfg),NEURALMESH_BRIDGE_KEY:secret.toString('hex'),NEURALMESH_GITHUB_TOKEN:'test-only',VERCEL_ENV:'production',VERCEL_GIT_COMMIT_REF:'main',VERCEL_GIT_COMMIT_SHA:'a'.repeat(40)};
 const old=Object.fromEntries(Object.keys(env).map(k=>[k,process.env[k]]));Object.assign(process.env,env);t.after(()=>{for(const [k,v] of Object.entries(old))if(v===undefined)delete process.env[k];else process.env[k]=v;});
 let sent=null,branchSha='a'.repeat(40);const run={id:123,head_sha:'a'.repeat(40),head_branch:'main',event:'workflow_dispatch',path:'.github/workflows/stage21-chat.yml',display_title:'NeuralMesh chat '+scopedId('alpha',id,secret),status:'in_progress'};
 t.mock.method(globalThis,'fetch',async(url,options)=>{
  const u=new URL(url);
  if(u.pathname.endsWith('/branches/main'))return Response.json({commit:{sha:branchSha}});
  if(u.pathname.endsWith('/dispatches')){sent=JSON.parse(options.body).inputs;return new Response(null,{status:204});}
  if(u.pathname.endsWith('/runs/123'))return Response.json(run);
  if(u.pathname.endsWith('/stage21-chat.yml/runs'))return Response.json({workflow_runs:[]});
  if(u.pathname.endsWith('/stage21-chat.yml'))return Response.json({state:'active'});
  throw Error('Unexpected request');
 });
 const call=async(project,access,method,body,query)=>{const res={setHeader(){},status(n){this.code=n;return this;},json(x){this.data=x;return this;}};await connect({method,headers:{'x-neuralmesh-project':project,authorization:'Bearer '+access},body,query},res);return res;};
 assert.equal((await call('alpha',other,'GET',null,{version:'1',health:'1'})).code,401);
 assert.equal((await call('alpha',token,'GET',null,{version:'1',health:'1'})).data.memory,'disabled');
 const r=await call('alpha',token,'POST',{version:1,id,message:'Explain the result'},{});assert.equal(r.code,202);assert.equal(r.data.id,id);assert.equal(sent.brain_write,'false');
 const q=open(sent.envelope,secret,sent.request_id,'request');assert.equal(q.externalProject,'alpha');assert.equal(q.recordExperience,false);assert.equal(q.id,scopedId('alpha',id,secret));assert.equal(q.expectedCommit,'a'.repeat(40));
 assert.equal((await call('alpha',token,'GET',null,{version:'1',id,runId:'123'})).data.status,'in_progress');
 assert.equal((await call('beta',other,'GET',null,{version:'1',id,runId:'123'})).data.status,'awaiting-run');
 assert.equal((await call('alpha',token,'POST',{version:1,id,message:'hello',memory:[{text:'private'}]},{})).code,400);
 const extra=await call('earth-observatory',earth,'GET',null,{version:'1',health:'1'});
 assert.equal(extra.data.project,'earth-observatory');assert.equal(extra.data.memory,'disabled');
 assert.equal((await call('earth-observatory',token,'GET',null,{version:'1',health:'1'})).code,401);
 assert.equal((await call('earth-observatory',earth,'GET',null,{version:'1',id,runId:'123'})).data.status,'awaiting-run');
 const earthRequest=await call('earth-observatory',earth,'POST',{version:1,id,message:'Explain the result'},{});
 assert.equal(earthRequest.code,202);
 const earthEnvelope=open(sent.envelope,secret,sent.request_id,'request');
 assert.equal(earthEnvelope.externalProject,'earth-observatory');
 assert.equal(earthEnvelope.id,scopedId('earth-observatory',id,secret));
 assert.equal(earthEnvelope.recordExperience,false);
 branchSha='b'.repeat(40);sent=null;
 assert.equal((await call('alpha',token,'POST',{version:1,id,message:'Explain the result'},{})).code,503);assert.equal(sent,null);
 assert.equal((await call('alpha',token,'GET',null,{version:'1',health:'1'})).code,503);
 branchSha='a'.repeat(40);process.env.VERCEL_ENV='preview';process.env.VERCEL_GIT_COMMIT_REF='stage25/operational-mesh';
 assert.equal((await call('alpha',token,'POST',{version:1,id,message:'Explain the result'},{})).code,503);assert.equal(sent,null);
 process.env.VERCEL_ENV='production';process.env.VERCEL_GIT_COMMIT_REF='main';delete process.env.VERCEL_GIT_COMMIT_SHA;
 assert.equal((await call('alpha',token,'GET',null,{version:'1',health:'1'})).code,503);

});
