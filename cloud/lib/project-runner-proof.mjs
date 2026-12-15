// Hosted integration proof: actual GitHub dispatch via the authenticated endpoint
// handler, with ephemeral project tokens. Not a deployed Vercel HTTPS smoke test.
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import connect from '../api/connect.mjs';
const {GITHUB_REPOSITORY:repo,GITHUB_SHA:sha,GITHUB_REF_NAME:ref,RUNNER_TEMP:tmp,NEURALMESH_GITHUB_TOKEN:gh}=process.env;
assert.equal(repo,'SouthPaw302/NeuralMesh');
assert.equal(ref,'stage27/operational-release');
assert(gh&&tmp&&process.env.NEURALMESH_BRIDGE_KEY);
const alpha=crypto.randomBytes(32).toString('base64url'),beta=crypto.randomBytes(32).toString('base64url');
const digest=s=>crypto.createHash('sha256').update(s).digest('hex');
process.env.NEURALMESH_PROJECT_KEYS=JSON.stringify({alpha:digest(alpha),beta:digest(beta)});
const id=crypto.randomUUID(),receipt={schema:'neuralmesh-project-runner-proof-v1',sha,ref,checks:{},runId:null};
const check=(name,ok)=>{receipt.checks[name]=!!ok;assert(ok,name);};
const call=async(project,token,method,body,query)=>{
 const res={setHeader(){},status(code){this.code=code;return this;},json(data){this.data=data;return this;}};
 await connect({method,headers:{'x-neuralmesh-project':project,authorization:'Bearer '+token},body,query},res);
 return res;
};
const api=async route=>{
 const r=await fetch('https://api.github.com/repos/'+repo+route,{headers:{Authorization:'Bearer '+gh,Accept:'application/vnd.github+json'},signal:AbortSignal.timeout(20000)});
 assert(r.ok,'GitHub request failed');return r.json();
};
try{
 const health=await call('alpha',alpha,'GET',null,{version:'1',health:'1'});
 check('matchingRevision',health.code===200&&health.data.commit===sha&&health.data.memory==='disabled');
 check('wrongProjectTokenDenied',(await call('beta',alpha,'GET',null,{version:'1',health:'1'})).code===401);
 check('ownerFeatureDenied',(await call('alpha',alpha,'POST',{version:1,id,message:'remember: private'},{})).code===400);
 const submitted=await call('alpha',alpha,'POST',{version:1,id,mode:'auto',message:'Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.',context:'',history:[]},{});
 check('authenticatedDispatch',submitted.code===202&&submitted.data.id===id);
 let final;const until=Date.now()+29*60_000;
 while(Date.now()<until){
  const res=await call('alpha',alpha,'GET',null,{version:'1',id,...(receipt.runId?{runId:String(receipt.runId)}:{})});
  assert.equal(res.code,200);if(res.data.runId)receipt.runId=res.data.runId;
  if(res.data.status==='completed'){final=res.data;break;}
  await new Promise(r=>setTimeout(r,10000));
 }
 check('finalQualified',final?.conclusion==='success'&&typeof final.answer?.output==='string'&&final.answer.quality?.length===0);
 check('projectResponseScoped',!['trace','preview','journalStatus','experienceJournal','recalled','reflection'].some(k=>Object.hasOwn(final,k)||Object.hasOwn(final.answer,k)));
 check('cooperativeExecution',final.answer.execution?.assigned===20&&final.answer.execution?.accepted>=12&&final.answer.execution?.manifestSha&&final.answer.origin==='analytical-cortex');
 const denied=await call('beta',beta,'GET',null,{version:'1',id,runId:String(receipt.runId)});
 check('crossProjectPollDenied',denied.code===200&&denied.data.status==='awaiting-run'&&!denied.data.answer);
 const run=await api('/actions/runs/'+receipt.runId);check('actualRunnerRevision',run.head_sha===sha&&run.head_branch===ref);
 const jobs=(await api('/actions/runs/'+receipt.runId+'/jobs?per_page=100')).jobs;
 const plan=jobs.find(j=>j.name==='mesh-plan');
 check('privateDriveRestoreSkipped',plan?.steps?.some(s=>s.name==='Restore authorized Second Brain once'&&s.conclusion==='skipped')&&!jobs.some(j=>j.steps?.some(s=>/Restore authorized Second Brain/.test(s.name)&&s.conclusion==='success')));
 const artifacts=(await api('/actions/runs/'+receipt.runId+'/artifacts?per_page=100')).artifacts;
 check('noPrivateJournal',!artifacts.some(a=>a.name==='neuralmesh-experience-v1'));
 receipt.execution={assigned:final.answer.execution.assigned,accepted:final.answer.execution.accepted,jobs:final.answer.execution.jobs,quality:final.answer.quality,origin:final.answer.origin,inferenceMs:final.answer.inferenceMs};
 receipt.pass=true;
}catch(e){receipt.pass=false;process.exitCode=1;console.error('Authenticated runner proof failed; no private data exported.');}
finally{await fs.writeFile(path.join(tmp,'stage27-project-proof.json'),JSON.stringify(receipt,null,2)+'\n');console.log(JSON.stringify(receipt));}
