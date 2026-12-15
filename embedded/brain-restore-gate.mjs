import {appendFileSync} from 'node:fs';
import {key,open,validate} from '../cloud/lib/protocol.mjs';
import {isBrainRequest,isBrainWrite} from './brain-intent.mjs';
import {needsBrain,needsModels} from './cloud-executive.mjs';
try{
 const q=validate(open(process.env.MESH_ENVELOPE,key(process.env.NEURALMESH_BRIDGE_KEY),process.env.MESH_REQUEST_ID,'request'));
 if(q.id!==process.env.MESH_REQUEST_ID||!Number.isFinite(q.issued)||Math.abs(Date.now()-q.issued)>7200000)throw Error();
 if(isBrainWrite(q)!==(process.env.BRAIN_WRITE==='true'))throw Error();
 appendFileSync(process.env.GITHUB_OUTPUT,'requested='+(!q.externalProject&&needsBrain(q))+'\nwrite='+isBrainWrite(q)+'\nmodels='+needsModels(q)+'\n');
}catch{throw Error('Authenticated request check failed');}
