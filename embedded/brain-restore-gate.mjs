import {appendFileSync} from 'node:fs';
import {key,open,validate} from '../cloud/lib/protocol.mjs';
import {isBrainRequest} from './brain-intent.mjs';
try{
 const q=validate(open(process.env.MESH_ENVELOPE,key(process.env.NEURALMESH_BRIDGE_KEY),process.env.MESH_REQUEST_ID,'request'));
 if(q.id!==process.env.MESH_REQUEST_ID||!Number.isFinite(q.issued)||Math.abs(Date.now()-q.issued)>7200000)throw Error();
 appendFileSync(process.env.GITHUB_OUTPUT,'requested='+isBrainRequest(q)+'\n');
}catch{throw Error('Authenticated request check failed');}
