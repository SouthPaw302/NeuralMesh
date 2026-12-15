import {appendFileSync} from 'node:fs';
import {key,open,validate} from '../cloud/lib/protocol.mjs';
import {isBrainWrite} from './brain-intent.mjs';
import {meshRequest} from './mesh-chat-contract.mjs';
let mesh=false,external=false;
if(process.env.MESH_SYNTHETIC==='true')mesh=true;
else if(process.env.GITHUB_EVENT_NAME==='workflow_dispatch'){
 const q=validate(open(process.env.MESH_ENVELOPE,key(process.env.NEURALMESH_BRIDGE_KEY),process.env.MESH_REQUEST_ID,'request'));
 if(q.id!==process.env.MESH_REQUEST_ID||!Number.isFinite(q.issued)||Math.abs(Date.now()-q.issued)>7200000||isBrainWrite(q)!==(process.env.BRAIN_WRITE==='true'))throw Error('Invalid authenticated task');
 if(q.expectedCommit!==undefined&&q.expectedCommit!==process.env.GITHUB_SHA)throw Error('Deployment revision differs from runner revision');
 if(process.env.GH_TOKEN){
  const branch=encodeURIComponent(process.env.GITHUB_REF_NAME);
  const url='https://api.github.com/repos/'+process.env.GITHUB_REPOSITORY+'/actions/workflows/stage21-chat.yml/runs?event=workflow_dispatch&branch='+branch+'&per_page=100';
  const response=await fetch(url,{headers:{Authorization:'Bearer '+process.env.GH_TOKEN,Accept:'application/vnd.github+json'},signal:AbortSignal.timeout(15000)});
  if(!response.ok)throw Error('Could not verify request uniqueness');
  const {workflow_runs:runs}=await response.json();
  if(runs.some(run=>run.id<Number(process.env.GITHUB_RUN_ID)&&run.display_title==='NeuralMesh chat '+q.id))throw Error('Duplicate request; original run retained');
 }
 external=!!q.externalProject;
 mesh=meshRequest(q)&&!isBrainWrite(q);
}
appendFileSync(process.env.GITHUB_OUTPUT,'mesh='+mesh+'\nexternal='+external+'\n');
