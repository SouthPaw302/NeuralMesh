// Paired actual workflow_dispatch requests against immutable Stage 25 and exact candidate.
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {key,seal,open,readZip} from '../cloud/lib/protocol.mjs';
const exec=promisify(execFile),repository=process.env.GITHUB_REPOSITORY;
assert.equal(repository,'SouthPaw302/NeuralMesh');
const token=process.env.GH_TOKEN,k=key(process.env.NEURALMESH_BRIDGE_KEY);
assert(token);
const candidate={ref:process.env.GITHUB_REF_NAME,sha:process.env.GITHUB_SHA};
assert(candidate.ref.startsWith('stage26/'));
const baseline={ref:'snapshot/stage25-working-2026-12-15',sha:'35f0d23a4eb0d45d3e423d1c741532cbcb04c719'};
const api='https://api.github.com/repos/'+repository;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function request(route,options={}){
 const res=await fetch(api+route,{...options,headers:{Authorization:'Bearer '+token,Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28',...(options.headers??{})},signal:AbortSignal.timeout(30000)});
 if(!res.ok)throw Error('GitHub request failed: '+res.status);
 return res;
}
const json=async route=>(await request(route)).json();
const publicPrompt='Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.';
async function zip(artifact){
 const bytes=Buffer.from(await (await request('/actions/artifacts/'+artifact.id+'/zip')).arrayBuffer());
 assert(bytes.length<=2000000,'receipt too large');return bytes;
}
async function telemetry(artifact){
 const folder=await fs.mkdtemp(path.join(process.env.RUNNER_TEMP,'stage26-latency-'));
 try{
  const file=path.join(folder,'artifact.zip');await fs.writeFile(file,await zip(artifact));
  const list=await exec('unzip',['-Z1',file]);assert.equal(list.stdout.trim(),'telemetry-summary.json');
  const data=await exec('unzip',['-p',file,'telemetry-summary.json'],{maxBuffer:200000});
  const t=JSON.parse(data.stdout);assert.equal(t.schema,'neuralmesh-stage26-telemetry-v1');
  return {manifestAvailable:t.manifestAvailable===true,plannedSlots:t.plannedSlots,assignedSlots:t.assignedSlots,acceptedSlots:t.acceptedSlots,missingJobs:t.wave1?.missingJobs??null,recoveredSlots:t.recoveredSlots??null};
 }finally{await fs.rm(folder,{recursive:true,force:true});}
}
async function dispatch(target,label){
 const ref=await json('/branches/'+encodeURIComponent(target.ref));assert.equal(ref.commit.sha,target.sha,'qualification ref changed');
 const id=crypto.randomUUID(),issued=Date.now(),title='NeuralMesh chat '+id;
 const q={id,mode:'auto',message:publicPrompt,context:'',history:[],issued,recordExperience:false,expectedCommit:target.sha};
 await request('/actions/workflows/stage21-chat.yml/dispatches',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:target.ref,inputs:{request_id:id,envelope:seal(q,k,id,'request'),brain_write:'false'}})});
 const until=issued+29*60_000;let run=null;
 while(Date.now()<until){
  if(!run){
   const list=await json('/actions/workflows/stage21-chat.yml/runs?event=workflow_dispatch&branch='+encodeURIComponent(target.ref)+'&per_page=100');
   run=list.workflow_runs.find(x=>x.display_title===title&&x.head_sha===target.sha);
  }else run=await json('/actions/runs/'+run.id);
  if(run?.status==='completed')break;
  await sleep(15000);
 }
 if(!run||run.status!=='completed')return {label,runId:run?.id??null,status:'timeout'};
 const list=(await json('/actions/runs/'+run.id+'/artifacts?per_page=100')).artifacts;
 const packet=list.find(x=>x.name==='mesh-chat-'+id+'-'+run.run_attempt);
 if(!packet)return {label,runId:run.id,status:'missing-response',conclusion:run.conclusion};
 const answer=open(readZip(await zip(packet)),k,id,'response');
 assert.equal(answer.commit,target.sha);assert.equal(answer.id,id);
 const measured={label,runId:run.id,status:run.conclusion,wallMs:answer.inferenceMs??null,workflowMs:Date.parse(run.updated_at)-Date.parse(run.created_at),qualityPass:Array.isArray(answer.quality)&&answer.quality.length===0,assigned:answer.execution?.assigned??null,accepted:answer.execution?.accepted??null,jobs:answer.execution?.jobs??null,manifest:!!answer.execution?.manifestSha};
 if(label==='candidate'){
  const item=list.find(x=>x.name==='stage26-telemetry-'+run.run_attempt);
  measured.telemetry=item?await telemetry(item):null;
 }
 console.log(JSON.stringify(measured));return measured;
}
const rows=[],out=path.join(process.env.RUNNER_TEMP,'stage26-live-latency.json');
function report(){
 const eligible=r=>r.status==='success'&&r.qualityPass&&r.assigned===20&&r.manifest&&Number.isFinite(r.wallMs)&&r.wallMs>0;
 const before=rows.filter(r=>r.label==='baseline'&&eligible(r));
 const after=rows.filter(r=>r.label==='candidate'&&eligible(r)&&r.telemetry?.manifestAvailable&&r.telemetry.assignedSlots===20);
 const mean=x=>x.length?x.reduce((s,r)=>s+r.wallMs,0)/x.length:null;
 const b=mean(before),a=mean(after),reduction=b&&a?(b-a)/b:null;
 return {schema:'neuralmesh-stage26-live-latency-v1',rows,baselineMeanMs:b,candidateMeanMs:a,reduction,pass:before.length===2&&after.length===2&&reduction>=.35,scope:'Two paired authenticated dispatches per revision. Candidate may use warmed caches. Cold setup is observed separately in synthetic logs. No memory writes.'};
}
try{
 for(const [target,label] of [[baseline,'baseline'],[candidate,'candidate'],[candidate,'candidate'],[baseline,'baseline']]){
  try{rows.push(await dispatch(target,label));}catch{rows.push({label,status:'measurement-unavailable'});}
  await fs.writeFile(out,JSON.stringify(report(),null,2)+'\n');
 }
}finally{
 const result=report();await fs.writeFile(out,JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify({pass:result.pass,reduction:result.reduction,observed:rows.length}));if(!result.pass)process.exitCode=1;
}
