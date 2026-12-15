// Read only the authenticated plan and derive local cache roles before installing dependencies.
// No plaintext task, secret, or cross-job role map is exported.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {key,open} from '../cloud/lib/protocol.mjs';
import {unwrap} from './computation-primitives.mjs';
import {reviewersFor} from './mesh-chat-contract.mjs';
import {replacementJobs,verifyLeases} from './mesh-chat-operations.mjs';
const allowed=new Set(['embedding','generation','coding','reasoning','math']);
export function resolveCacheRoles(plan,phase,target,retry=null){
 const p=unwrap(plan);
 assert.equal(p.schema,'neuralmesh-chat-plan-v2');
 let slots=[],roles=[];
 if(phase==='worker'||phase==='replacement'){
  let jobs=p.allocation.jobs;
  if(phase==='replacement'){
   const r=unwrap(retry);
   assert.equal(r.schema,'neuralmesh-chat-retry-v1');
   for(const [k,v] of Object.entries({run:p.run,commit:p.commit,id:p.id,runAttempt:p.runAttempt,planHash:plan.sha256}))assert.equal(r[k],v);
   assert.deepEqual(r.initial.map(x=>x.slot),p.tasks.map(x=>x.id));
   assert.deepEqual(r.jobs,replacementJobs(jobs,r.initial));
   verifyLeases(r.leases,r.jobs,2,p.deadline);
   jobs=r.jobs;
  }
  const job=jobs.find(j=>j.id===target);assert(job,'Cache target not allocated');
  slots=job.tasks;
 }else if(phase==='control'){
  assert(p.leases.some(l=>l.slot===target),'Cache target not allocated');slots=[target];
 }else if(phase==='review'){
  assert(p.reviewSlots.includes(target),'Cache reviewer not allocated');
  const reviewer=reviewersFor(p.q).find(x=>x.id===target);assert(reviewer);roles=[reviewer.role];
 }else if(phase==='synthesis'){
  // Escalation and assisted Cortex weights are acquired lazily by load/invokeCortex.
  roles=[];
 }else throw Error('Unknown cache phase');
 for(const slot of slots){const task=p.tasks.find(t=>t.id===slot);assert(task);roles.push(task.role);}
 assert(roles.every(role=>allowed.has(role)),'Unrecognized cache role');
 return [...new Set(['embedding',...roles])];
}
export async function readCachePlan({env=process.env,readFile=fs.readFile}={}){
 const synthetic=env.MESH_SYNTHETIC==='true',id=synthetic?'00000000-0000-4000-8000-000000000020':env.MESH_REQUEST_ID;
 const k=synthetic?Buffer.alloc(32,17):key(env.NEURALMESH_BRIDGE_KEY),run=env.GITHUB_RUN_ID,commit=env.GITHUB_SHA,attempt=Number(env.GITHUB_RUN_ATTEMPT??1);
 assert(run&&commit&&id&&env.RUNNER_TEMP);
 const read=async(dir,name)=>open((await readFile(path.join(env.RUNNER_TEMP,dir,name+'.txt'),'utf8')).trim(),k,id,'mesh-chat-'+run+'-'+commit+'-'+attempt+'-'+name);
 const plan=await read('mesh-plan','plan'),p=unwrap(plan);
 for(const [k,v] of Object.entries({run,commit,id,runAttempt:attempt}))assert.equal(p[k],v);
 const retry=env.CACHE_PHASE==='replacement'?await read('mesh-retry','retry'):null;
 return resolveCacheRoles(plan,env.CACHE_PHASE,env.CACHE_TARGET,retry);
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 try{const roles=await readCachePlan();await fs.appendFile(process.env.GITHUB_OUTPUT,'roles='+JSON.stringify(roles)+'\n');}
 catch{console.error('Authenticated cache role selection failed; private data suppressed.');process.exitCode=1;}
}
