import {appendFileSync} from 'node:fs';
import {key,open,validate} from '../cloud/lib/protocol.mjs';
import {isBrainWrite} from './brain-intent.mjs';
import {meshRequest} from './mesh-chat-contract.mjs';
let mesh=false;
if(process.env.MESH_SYNTHETIC==='true')mesh=true;
else if(process.env.GITHUB_EVENT_NAME==='workflow_dispatch'){
 const q=validate(open(process.env.MESH_ENVELOPE,key(process.env.NEURALMESH_BRIDGE_KEY),process.env.MESH_REQUEST_ID,'request'));
 if(q.id!==process.env.MESH_REQUEST_ID||!Number.isFinite(q.issued)||Math.abs(Date.now()-q.issued)>7200000||isBrainWrite(q)!==(process.env.BRAIN_WRITE==='true'))throw Error('Invalid authenticated task');
 if(q.expectedCommit!==undefined&&q.expectedCommit!==process.env.GITHUB_SHA)throw Error('Deployment revision differs from runner revision');
 mesh=meshRequest(q)&&!isBrainWrite(q);
}
appendFileSync(process.env.GITHUB_OUTPUT,'mesh='+mesh+'\n');
