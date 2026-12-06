import crypto from 'node:crypto';
import {makeExperience,journalName,uuid} from '../lib/experience.mjs';
import {isBrainWrite} from '../lib/brain-intent.mjs';
import {auth,key,seal,open,validate,validId,readZip} from '../lib/protocol.mjs';
const repo='https://api.github.com/repos/SouthPaw302/NeuralMesh',wf='stage21-chat.yml',ref='main';
const send=(res,status,data)=>{res.status(status).json(data);};
async function gh(path,options={}){const r=await fetch(repo+path,{...options,headers:{Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28',Authorization:'Bearer '+process.env.NEURALMESH_GITHUB_TOKEN,...options.headers},signal:AbortSignal.timeout(20000)});if(!r.ok)throw Object.assign(Error('GitHub request failed'),{upstream:r.status});if(r.status===204)return null;return r.json();}
async function findRun(workflow,title,runId){
 if(runId){
  const run=await gh('/actions/runs/'+runId);
  return run.display_title===title&&run.event==='workflow_dispatch'&&run.head_branch===ref&&
   run.path?.split('@')[0]==='.github/workflows/'+workflow?run:null;
 }
 for(let page=1;page<=3;page++){
  const list=await gh('/actions/workflows/'+workflow+'/runs?event=workflow_dispatch&branch='+ref+'&per_page=100&page='+page);
  const run=list.workflow_runs.find(x=>x.display_title===title);
  if(run)return run;
  if(list.workflow_runs.length<100)break;
 }
 return null;
}
async function readResult(artifact,run,id,k,kind){
 if(artifact.size_in_bytes>2000000)throw Error('Artifact exceeds limit');
 const dl=await fetch(repo+'/actions/artifacts/'+artifact.id+'/zip',{headers:{Authorization:'Bearer '+process.env.NEURALMESH_GITHUB_TOKEN,Accept:'application/vnd.github+json'},redirect:'manual',signal:AbortSignal.timeout(20000)});
 if(dl.status!==302)throw Error('Artifact download unavailable');const loc=new URL(dl.headers.get('location'));if(loc.protocol!=='https:')throw Error('Invalid artifact URL');
 const zip=await fetch(loc,{signal:AbortSignal.timeout(20000)});if(!zip.ok||Number(zip.headers.get('content-length')||0)>2000000)throw Error('Artifact unavailable');
 const reader=zip.body.getReader();const chunks=[];let bytes=0;while(true){const {done,value}=await reader.read();if(done)break;bytes+=value.length;if(bytes>2000000){await reader.cancel();throw Error('Artifact too large');}chunks.push(Buffer.from(value));}
 const answer=open(readZip(Buffer.concat(chunks)),k,id,kind);
 if(answer.id!==id||answer.runId!==String(run.id)||answer.commit!==run.head_sha)throw Error('Result provenance mismatch');
 if(kind==='response-preview'&&(answer.origin!=='independent-cortex'||!Array.isArray(answer.quality)||answer.quality.length||typeof answer.output!=='string'||!answer.output.trim()))throw Error('Invalid preview');
 return answer;
}
export default async function handler(req,res){res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');const password=process.env.NEURALMESH_ACCESS_TOKEN;if(!password||password.length<24)return send(res,503,{error:'Owner access is not configured'});if(!auth(req.headers.authorization,password))return send(res,401,{error:'Access denied'});try{
 if(!process.env.NEURALMESH_GITHUB_TOKEN)return send(res,503,{error:'GitHub bridge credentials are not configured'});
 const k=key(process.env.NEURALMESH_BRIDGE_KEY);
 if(req.method==='POST'){const body=typeof req.body==='string'?JSON.parse(req.body):req.body;if(body?.kind==='experience'){
  let x;try{
   if(JSON.stringify(body).length>9000||!uuid(body.id)||!['arithmetic','local-greeting','embedding'].includes(body.role)||typeof body.message!=='string'||body.message.length>2000||!body.message.trim()||typeof body.answer!=='string'||body.answer.length>5000)throw Error();
   x=makeExperience({id:body.id,message:body.message,issued:body.occurredAt},{role:body.role,output:body.answer},'browser');
  }catch{return send(res,400,{error:'Invalid local experience'});}
  const packet=JSON.stringify({id:x.id,envelope:seal(x,k,x.id,'experience')});
  await gh('/actions/workflows/experience-intake.yml/dispatches',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref,inputs:{packet}})});
  return send(res,202,{id:x.id,status:'queued',kind:'experience'});
 }if(['distributed-benchmark','stage24-pilot'].includes(body?.kind)){const id=crypto.randomUUID(),kind=body.kind,workflow=kind==='stage24-pilot'?'stage24-runner-pilot.yml':'stage13-reasoning.yml';await gh('/actions/workflows/'+workflow+'/dispatches',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref,inputs:{research_id:id}})});return send(res,202,{id,status:'submitted',kind});}if(!body||typeof body!=='object')return send(res,400,{error:'Invalid request'});if(JSON.stringify(body).length>9000)return send(res,400,{error:'Request too large'});let q;try{q=validate({...body,id:crypto.randomUUID()});}catch{return send(res,400,{error:'Invalid task or context'});}
 const payload=seal({...q,issued:Date.now()},k,q.id,'request');await gh('/actions/workflows/'+wf+'/dispatches',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref,inputs:{request_id:q.id,envelope:payload,brain_write:isBrainWrite(q)?'true':'false'}})});return send(res,202,{id:q.id,status:'submitted'});}
 if(req.method!=='GET'){res.setHeader('Allow','GET, POST');return send(res,405,{error:'Method not allowed'});}
 if(req.query.health==='1'){const workflow=await gh('/actions/workflows/'+wf);if(workflow.state!=='active')return send(res,503,{error:'Research workflow is not active'});return send(res,200,{status:'configured',mode:'research',workflow:wf,ref});}
 const runId=req.query.runId;if(runId!==undefined&&(typeof runId!=='string'||!/^\d{1,16}$/.test(runId)))return send(res,400,{error:'Invalid run id'});
 if(req.query.research){const rid=req.query.research,kind=req.query.kind??'distributed-benchmark';if(!validId(rid)||!['distributed-benchmark','stage24-pilot'].includes(kind))return send(res,400,{error:'Invalid research request'});const pilot=kind==='stage24-pilot';const run=await findRun(pilot?'stage24-runner-pilot.yml':'stage13-reasoning.yml',(pilot?'NeuralMesh stage24 pilot ':'NeuralMesh research ')+rid,runId);if(!run)return send(res,200,{id:rid,status:'awaiting-run'});return send(res,200,{id:rid,runId:run.id,status:run.status,conclusion:run.conclusion,url:run.html_url,kind});}
 const id=req.query.id;if(!validId(id))return send(res,400,{error:'Invalid request id'});
 const run=await findRun(wf,'NeuralMesh chat '+id,runId);if(!run)return send(res,200,{id,status:'awaiting-run'});
 const info={id,runId:run.id,status:run.status,conclusion:run.conclusion,url:run.html_url};
 const complete=run.status==='completed';
 if(!complete&&(run.status!=='in_progress'||req.query.skipPreview==='1'))return send(res,200,info);
 const {artifacts}=await gh('/actions/runs/'+run.id+'/artifacts?per_page=100');
 const final=artifacts.find(x=>x.name==='mesh-chat-'+id&&!x.expired);
 if(complete&&final){
  const answer=await readResult(final,run,id,k,'response');
  return send(res,200,{...info,answer,journalStatus:answer.experienceJournal==='disabled'?'disabled':artifacts.some(a=>a.name===journalName&&!a.expired)?'queued-for-drive':'unavailable'});
 }
 if(complete&&run.conclusion==='success')return send(res,200,{...info,status:'result-pending'});
 const preview=artifacts.find(x=>x.name==='mesh-preview-'+id&&!x.expired);
 if(preview){
  // A missing or incomplete preview still leaves the normal polling path available.
  const answer=await readResult(preview,run,id,k,'response-preview').catch(()=>null);
  if(answer)return send(res,200,complete?{...info,answer,journalStatus:'unavailable'}:{...info,preview:answer});
 }
 return send(res,200,complete?{...info,error:'Runner did not complete successfully'}:info);
 }catch(e){return send(res,e.upstream===403||e.upstream===404?502:503,{error:e.upstream?'GitHub bridge rejected the request ('+e.upstream+')':'Bridge unavailable or misconfigured'});}}
