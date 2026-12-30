import crypto from 'node:crypto';
import {makeExperience,journalName,uuid} from '../lib/experience.mjs';
import {isBrainWrite} from '../lib/brain-intent.mjs';
import {browserHint} from '../lib/browser-route-hint.mjs';
import {auth,key,seal,open,validate,validId,readZip} from '../lib/protocol.mjs';
import {looksTyped} from '../lib/evidence-ledger-gate.mjs';
import {isRoutingRequest,routingRequest} from '../lib/deterministic-router.mjs';
import {handleEvidenceBody} from './evidence.mjs';
const repo='https://api.github.com/repos/SouthPaw302/NeuralMesh',wf='stage21-chat.yml';
const stage25Ref='stage25/operational-mesh';
const submissions=new Map();
// Warm-instance idempotency only. The durable ledger remains a separate improvement.
const submissionDigest=q=>crypto.createHash('sha256').update(JSON.stringify(q,(_key,value)=>value&&typeof value==='object'&&!Array.isArray(value)?Object.fromEntries(Object.keys(value).sort().map(k=>[k,value[k]])):value)).digest('hex');
function targetRef(project=null){
 const env=process.env;
 // Project requests must never run against a deployment lacking stateless isolation.
 // Pin them to the deployment revision and refuse unrelated previews.
 if(project){
  const sha=env.VERCEL_GIT_COMMIT_SHA??'';
  if(!/^[a-f0-9]{40}$/.test(sha))throw Error('Missing project deployment revision');
  if(env.VERCEL_ENV==='production'&&env.VERCEL_GIT_COMMIT_REF==='main')return {ref:'main',sha};
  if(env.VERCEL_ENV==='preview'&&env.VERCEL_GIT_COMMIT_REF==='stage27/operational-release')return {ref:'stage27/operational-release',sha};
  throw Error('Project connection is unavailable on this deployment');
 }
 if(env.VERCEL_ENV==='preview'&&env.VERCEL_GIT_COMMIT_REF===stage25Ref){
  if(!/^[a-f0-9]{40}$/.test(env.VERCEL_GIT_COMMIT_SHA??''))throw Error('Missing preview revision');
  return {ref:stage25Ref,sha:env.VERCEL_GIT_COMMIT_SHA};
 }
 return {ref:'main',sha:null};
}
const send=(res,status,data)=>{res.status(status).json(data);};
async function gh(path,options={}){const r=await fetch(repo+path,{...options,headers:{Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28',Authorization:'Bearer '+process.env.NEURALMESH_GITHUB_TOKEN,...options.headers},signal:AbortSignal.timeout(20000)});if(!r.ok)throw Object.assign(Error('GitHub request failed'),{upstream:r.status});if(r.status===204)return null;return r.json();}
async function findRun(workflow,title,runId,{ref,sha}){
 const matches=run=>run.display_title===title&&run.event==='workflow_dispatch'&&run.head_branch===ref&&
  run.path?.split('@')[0]==='.github/workflows/'+workflow&&(!sha||run.head_sha===sha);
 if(runId){
  const run=await gh('/actions/runs/'+runId);
  return matches(run)?run:null;
 }
 for(let page=1;page<=3;page++){
  const list=await gh('/actions/workflows/'+workflow+'/runs?event=workflow_dispatch&branch='+encodeURIComponent(ref)+'&per_page=100&page='+page);
  const run=list.workflow_runs.filter(matches).sort((a,b)=>a.id-b.id)[0];
  if(run)return run;
  if(list.workflow_runs.length<100)break;
 }
 return null;
}
async function jobActivity(run){
 const attempt=run.run_attempt??1;
 const {jobs}=await gh(`/actions/runs/${run.id}/attempts/${attempt}/jobs?per_page=100`);
 const visible=jobs.filter(x=>/^(?:Mesh worker [12] \/ worker-\d{2}|Semantic peer review \/ [0-3]|mesh-plan|mesh-retry-plan|mesh-accept|mesh-synthesis|cortex-baseline|inference)$/.test(x.name));
 return {queued:visible.filter(x=>x.status==='queued').length,running:visible.filter(x=>x.status==='in_progress').length,finished:visible.filter(x=>x.status==='completed'&&x.conclusion!=='skipped').length,retryJobs:visible.filter(x=>x.name.startsWith('Mesh worker 2 /')).length};
}
function runArtifact(artifacts,prefix,id,run){
 const attempt=run.run_attempt??1;
 const names=[prefix+id+'-'+attempt];
 if(attempt===1)names.push(prefix+id);
 return names.map(name=>artifacts.find(x=>x.name===name&&!x.expired)).find(Boolean);
}
async function readResult(artifact,run,id,k,kind){
 if(artifact.size_in_bytes>2000000)throw Error('Artifact exceeds limit');
 const dl=await fetch(repo+'/actions/artifacts/'+artifact.id+'/zip',{headers:{Authorization:'Bearer '+process.env.NEURALMESH_GITHUB_TOKEN,Accept:'application/vnd.github+json'},redirect:'manual',signal:AbortSignal.timeout(20000)});
 if(dl.status!==302)throw Error('Artifact download unavailable');const loc=new URL(dl.headers.get('location'));if(loc.protocol!=='https:')throw Error('Invalid artifact URL');
 const zip=await fetch(loc,{signal:AbortSignal.timeout(20000)});if(!zip.ok||Number(zip.headers.get('content-length')||0)>2000000)throw Error('Artifact unavailable');
 const reader=zip.body.getReader();const chunks=[];let bytes=0;while(true){const {done,value}=await reader.read();if(done)break;bytes+=value.length;if(bytes>2000000){await reader.cancel();throw Error('Artifact too large');}chunks.push(Buffer.from(value));}
 const answer=open(readZip(Buffer.concat(chunks)),k,id,kind);
 if(answer.id!==id||answer.runId!==String(run.id)||answer.commit!==run.head_sha||(answer.runAttempt??1)!==(run.run_attempt??1))throw Error('Result provenance mismatch');
 if(kind==='response-preview'&&(answer.origin!=='independent-cortex'||!Array.isArray(answer.quality)||answer.quality.length||typeof answer.output!=='string'||!answer.output.trim()))throw Error('Invalid preview');
 return answer;
}
export async function handleMesh(req,res,project=null){res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');const password=process.env.NEURALMESH_ACCESS_TOKEN;if(!project){if(!password||password.length<24)return send(res,503,{error:'Owner access is not configured'});if(!auth(req.headers.authorization,password))return send(res,401,{error:'Access denied'});}try{
 // Explicit typed contracts are handled locally after owner auth and before runner credentials or dispatch.
 if(req.method==='POST'){
  let request;try{request=typeof req.body==='string'?JSON.parse(req.body):req.body;}catch{return send(res,400,{error:'Invalid JSON'});}
  if(isRoutingRequest(request)){
   if(project)return send(res,403,{error:'Typed routing is owner-only'});
   const routed=routingRequest(request);return send(res,routed.http,routed.body);
  }
  if(looksTyped(request)||request?.kind==='evidence_gate_selftest'){
   if(project)return send(res,403,{error:'Typed evidence is owner-only'});
   return handleEvidenceBody(request,res);
  }
 }
 if(!process.env.NEURALMESH_GITHUB_TOKEN)return send(res,503,{error:'GitHub bridge credentials are not configured'});
 const k=key(process.env.NEURALMESH_BRIDGE_KEY);
 const target=targetRef(project),{ref}=target;
 if(project&&(req.method==='POST'||req.query?.health==='1')){
  const current=await gh('/branches/'+encodeURIComponent(ref));
  if(current.commit?.sha!==target.sha)return send(res,503,{error:'Deployment and runner revisions do not match'});
 }
 if(req.method==='POST'){const body=typeof req.body==='string'?JSON.parse(req.body):req.body;if(project&&body?.kind!==undefined)return send(res,400,{error:'Project requests are stateless inference only'});if(body?.kind==='experience'){
  if(ref!=='main')return send(res,409,{error:'Drive journal intake is available on the production cabin'});
  let x;try{
   if(body.recordExperience!==true||JSON.stringify(body).length>9000||!uuid(body.id)||!['arithmetic','local-greeting','embedding'].includes(body.role)||typeof body.message!=='string'||body.message.length>2000||!body.message.trim()||typeof body.answer!=='string'||body.answer.length>5000)throw Error();
   x=makeExperience({id:body.id,message:body.message,issued:body.occurredAt,recordExperience:true},{role:body.role,output:body.answer},'browser');
  }catch{return send(res,400,{error:'Invalid local experience'});}
  const packet=JSON.stringify({id:x.id,envelope:seal(x,k,x.id,'experience')});
  await gh('/actions/workflows/experience-intake.yml/dispatches',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref,inputs:{packet}})});
  return send(res,202,{id:x.id,status:'queued',kind:'experience'});
 }if(['distributed-benchmark','stage24-pilot'].includes(body?.kind)){const id=crypto.randomUUID(),kind=body.kind,workflow=kind==='stage24-pilot'?'stage24-runner-pilot.yml':'stage13-reasoning.yml';await gh('/actions/workflows/'+workflow+'/dispatches',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref,inputs:{research_id:id}})});return send(res,202,{id,status:'submitted',kind});}if(!body||typeof body!=='object')return send(res,400,{error:'Invalid request'});if(JSON.stringify(body).length>9000)return send(res,400,{error:'Request too large'});let q;try{
  const {clientRequestId,...task}=body;
  if(clientRequestId!==undefined&&!uuid(clientRequestId))throw Error('Invalid client request');
  delete task.externalProject;
  q=validate({...task,...(project?{externalProject:project}:{}),id:clientRequestId??crypto.randomUUID()});
 }catch{return send(res,400,{error:'Invalid task or context'});}
 if(ref!=='main'&&isBrainWrite(q))return send(res,409,{error:'Second Brain writes are available on the production cabin'});
 delete q.expectedCommit;
 const hint=browserHint(q);if(hint)q.browserHint=hint;else delete q.browserHint;
 const dispatch=async()=>{
  if(body.clientRequestId){
   const existing=await findRun(wf,'NeuralMesh chat '+q.id,undefined,target);
   if(existing)return {id:q.id,status:existing.status,runId:existing.id};
  }
  const payload=seal({...q,issued:Date.now(),...(target.sha?{expectedCommit:target.sha}:{})},k,q.id,'request');
  await gh('/actions/workflows/'+wf+'/dispatches',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref,inputs:{request_id:q.id,envelope:payload,brain_write:isBrainWrite(q)?'true':'false'}})});
  return {id:q.id,status:'submitted'};
 };
 if(!body.clientRequestId)return send(res,202,await dispatch());
 const submissionKey=ref+':'+(target.sha??'')+':'+q.id;
 const now=Date.now();
 for(const [entry,value] of submissions)if(value.expires<now)submissions.delete(entry);
 const fingerprint=submissionDigest(q),existingSubmission=submissions.get(submissionKey);
 if(existingSubmission&&existingSubmission.fingerprint!==fingerprint)return send(res,409,{error:'Client request ID already bound to different input'});
 if(!existingSubmission){
  if(submissions.size>=128)return send(res,429,{error:'Too many pending submissions'});
  const result=dispatch().catch(error=>{submissions.delete(submissionKey);throw error;});
  submissions.set(submissionKey,{result,expires:now+60000,fingerprint});
 }
 return send(res,202,await submissions.get(submissionKey).result);}
 if(req.method!=='GET'){res.setHeader('Allow','GET, POST');return send(res,405,{error:'Method not allowed'});}
 if(req.query.health==='1'){const workflow=await gh('/actions/workflows/'+wf);if(workflow.state!=='active')return send(res,503,{error:'Research workflow is not active'});return send(res,200,{status:'configured',mode:'research',workflow:wf,ref,commit:target.sha??process.env.VERCEL_GIT_COMMIT_SHA??null});}
 const runId=req.query.runId;if(runId!==undefined&&(typeof runId!=='string'||!/^\d{1,16}$/.test(runId)))return send(res,400,{error:'Invalid run id'});
 if(req.query.research){const rid=req.query.research,kind=req.query.kind??'distributed-benchmark';if(!validId(rid)||!['distributed-benchmark','stage24-pilot'].includes(kind))return send(res,400,{error:'Invalid research request'});const pilot=kind==='stage24-pilot';const run=await findRun(pilot?'stage24-runner-pilot.yml':'stage13-reasoning.yml',(pilot?'NeuralMesh stage24 pilot ':'NeuralMesh research ')+rid,runId,target);if(!run)return send(res,200,{id:rid,status:'awaiting-run'});return send(res,200,{id:rid,runId:run.id,status:run.status,conclusion:run.conclusion,url:run.html_url,kind});}
 const id=req.query.id;if(!validId(id))return send(res,400,{error:'Invalid request id'});
 const run=await findRun(wf,'NeuralMesh chat '+id,runId,target);if(!run)return send(res,200,{id,status:'awaiting-run'});
 const info={id,runId:run.id,status:run.status,conclusion:run.conclusion,url:run.html_url};
 const complete=run.status==='completed';
 if(req.query.activity==='1'&&run.status==='in_progress')info.activity=await jobActivity(run).catch(()=>null);
 if(!complete&&(run.status!=='in_progress'||req.query.skipPreview==='1'))return send(res,200,info);
 const {artifacts}=await gh('/actions/runs/'+run.id+'/artifacts?per_page=100');
 const final=runArtifact(artifacts,'mesh-chat-',id,run);
 if(complete&&final){
  const answer=await readResult(final,run,id,k,'response');
  return send(res,200,{...info,answer,journalStatus:answer.experienceJournal==='disabled'?'disabled':artifacts.some(a=>a.name===journalName&&!a.expired)?'queued-for-drive':'unavailable'});
 }
 if(complete&&run.conclusion==='success')return send(res,200,{...info,status:'result-pending'});
 const preview=runArtifact(artifacts,'mesh-preview-',id,run);
 if(preview){
  // A missing or incomplete preview still leaves the normal polling path available.
  const answer=await readResult(preview,run,id,k,'response-preview').catch(()=>null);
  if(answer)return send(res,200,complete?{...info,answer,journalStatus:'unavailable'}:{...info,preview:answer});
 }
 return send(res,200,complete?{...info,error:'Runner did not complete successfully'}:info);
 }catch(e){return send(res,e.upstream===403||e.upstream===404?502:503,{error:e.upstream?'GitHub bridge rejected the request ('+e.upstream+')':'Bridge unavailable or misconfigured'});}}

export default function handler(req,res){return handleMesh(req,res);}
