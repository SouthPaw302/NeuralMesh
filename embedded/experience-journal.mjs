import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {key,seal,open} from '../cloud/lib/protocol.mjs';
import {makeExperience,validateExperience,uuid} from '../cloud/lib/experience.mjs';
export function packExperience(x,k){validateExperience(x);return JSON.stringify({id:x.id,envelope:seal(x,k,x.id,'experience')});}
export function unpackExperience(raw,k){
 const w=JSON.parse(raw);if(!w||Object.keys(w).sort().join(',')!=='envelope,id'||!uuid(w.id))throw Error('Invalid journal packet');
 const x=validateExperience(open(w.envelope,k,w.id,'experience'));if(x.id!==w.id)throw Error('Mismatched experience');return x;
}
async function write(x,k,temp){
 const folder=path.join(temp,'experience-journal');await fs.mkdir(folder,{recursive:true});
 await fs.writeFile(path.join(folder,'response.txt'),packExperience(x,k)+'\n',{mode:0o600});
}
export async function captureExperience(q,result,origin,k,temp){
 try{const x=makeExperience(q,result,origin);if(!x)return 'disabled';await write(x,k,temp);return 'prepared';}
 catch{console.log('EXPERIENCE_CAPTURE_FAILED');return 'unavailable';}
}
if(process.argv[1]===fileURLToPath(import.meta.url)){
 try{
  const k=key(process.env.NEURALMESH_BRIDGE_KEY),x=unpackExperience(process.env.EXPERIENCE_PACKET,k);
  if(x.origin!=='browser')throw Error();
  await write(x,k,process.env.RUNNER_TEMP);console.log('EXPERIENCE_PACKET_VALIDATED=true');
 }catch{console.error('Experience intake rejected; content suppressed.');process.exitCode=1;}
}
