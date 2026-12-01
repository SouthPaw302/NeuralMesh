import fs from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
import {key,readZip} from '../cloud/lib/protocol.mjs';
import {journalName} from '../cloud/lib/experience.mjs';
import {unpackExperience} from './experience-journal.mjs';
import {ipc} from './brain-maintenance.mjs';
import {emptyCheckpoint,evaluatePlasticity} from './mesh-chat-plasticity.mjs';
import {loadModel,encode} from './cognitive-router.mjs';
const exec=promisify(execFile),repo='https://api.github.com/repos/SouthPaw302/NeuralMesh';
export function selectPending(artifacts,known,repositoryId,limit=100){
 const seen=new Set(known.map(String));
 return artifacts.filter(a=>a.name===journalName&&!a.expired&&!seen.has(String(a.id))&&a.workflow_run?.head_branch==='main'&&String(a.workflow_run?.head_repository_id)===String(repositoryId)&&Number.isSafeInteger(a.id)&&a.size_in_bytes<=100000).sort((a,b)=>a.id-b.id).slice(0,limit);
}
async function github(url,token,redirect='follow'){
 const response=await fetch(url,{headers:{Authorization:'Bearer '+token,Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'},redirect,signal:AbortSignal.timeout(30000)});
 if(redirect==='manual'&&response.status===302)return response;
 if(!response.ok)throw Error('GitHub journal request failed');return response;
}
async function retrieve(a,token,k){
 const res=await github(repo+'/actions/artifacts/'+a.id+'/zip',token,'manual');
 if(res.status!==302)throw Error('Invalid journal redirect');
 const url=new URL(res.headers.get('location'));if(url.protocol!=='https:')throw Error('Invalid journal download');
 const dl=await fetch(url,{signal:AbortSignal.timeout(30000)});if(!dl.ok||Number(dl.headers.get('content-length')||0)>100000)throw Error('Journal unavailable');
 const reader=dl.body.getReader(),chunks=[];let n=0;
 while(true){const {done,value}=await reader.read();if(done)break;n+=value.length;if(n>100000){await reader.cancel();throw Error('Journal bound');}chunks.push(Buffer.from(value));}
 return {artifact:String(a.id),experience:unpackExperience(readZip(Buffer.concat(chunks)),k)};
}
async function main(){
 const token=process.env.GITHUB_TOKEN,db=process.env.NEURALMESH_BRAIN_DB,k=key(process.env.NEURALMESH_BRIDGE_KEY);
 if(!token||!db||!process.env.GITHUB_REPOSITORY_ID)throw Error();
 const known=await ipc('experience-ids',db),all=[];let truncated=false;
 for(let page=1;page<=20;page++){
  const data=await (await github(repo+'/actions/artifacts?name='+encodeURIComponent(journalName)+'&per_page=100&page='+page,token)).json();
  if(!Array.isArray(data.artifacts))throw Error();all.push(...data.artifacts);if(data.artifacts.length<100)break;if(page===20)truncated=true;
 }
 const pending=selectPending(all,known,process.env.GITHUB_REPOSITORY_ID),items=[];let unavailable=0;
 for(const a of pending){try{items.push(await retrieve(a,token,k));}catch{unavailable++;}}
 const stats=items.length?await ipc('experience-append',db,items):{inserted:0,duplicate:0,rejected:0,receipts:0};
 let indexed=0,indexUnavailable=false,pipe;
 try{
  const rows=await ipc('experience-rows',db);
  if(rows.length){
   await exec('python',['models.py','download','--role','embedding','--lock','verified-model-lock.json'],{timeout:420000,maxBuffer:2000000});
   pipe=await loadModel('embedding');const values=[];
   for(const r of rows)values.push({id:r.id,vector:await encode(pipe,r.title+' '+r.body)});
   await ipc('vectors',db,values);indexed=values.length;
  }
 }catch{indexUnavailable=true;}finally{if(pipe)await pipe.dispose();}
 let plasticity={changed:false,reason:'unavailable'};
 try{
  const base=await ipc('plasticity-active',db)??emptyCheckpoint();
  const result=evaluatePlasticity(base,await ipc('plasticity-pending',db));
  const {promoted:candidateEligible=false,...metrics}=result.changed?result.checkpoint.payload.metrics:{};
  // Peer selection is a proxy. Activation requires a matched final-answer comparison.
  plasticity={changed:false,candidateEligible,reason:candidateEligible?'awaiting-heldout-final-answer-comparison':result.reason,metrics:result.changed?metrics:null};
 }catch{}
 const changed=stats.receipts>0||indexed>0;
 if(process.env.GITHUB_OUTPUT)await fs.appendFile(process.env.GITHUB_OUTPUT,'changed='+changed+'\n');
 console.log(JSON.stringify({journal:'consolidation',...stats,indexed,indexUnavailable,unavailable,truncated,scanned:all.length,plasticity,changed}));
}
if(process.argv[1]===fileURLToPath(import.meta.url)){
 try{await main();}catch{console.error('Experience consolidation failed; private content suppressed.');process.exitCode=1;}
}
