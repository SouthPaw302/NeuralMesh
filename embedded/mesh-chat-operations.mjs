import assert from 'node:assert/strict';
import {randomUUID} from 'node:crypto';
import {wrap,unwrap} from './computation-primitives.mjs';
import {packetCheck} from './mesh-chat-contract.mjs';
import {checkSemanticPacket} from './mesh-chat-bus.mjs';

const maxLeaseMs=8*60_000;
export const deadlineMs=26*60_000;
const retryable=new Set(['missing','invalid','failed','expired']);

export function issueLeases(jobs,delivery,issuedAt,deadline){
 assert(delivery===1||delivery===2);
 const expiresAt=Math.min(deadline,issuedAt+maxLeaseMs);
 return jobs.flatMap(job=>job.tasks.map(slot=>({slot,job:job.id,delivery,token:randomUUID(),issuedAt,expiresAt})));
}

export function verifyLeases(leases,jobs,delivery,deadline){
 assert.deepEqual(leases.map(x=>[x.job,x.slot]),jobs.flatMap(j=>j.tasks.map(slot=>[j.id,slot])));
 assert.equal(new Set(leases.map(x=>x.token)).size,leases.length);
 for(const lease of leases){
  assert.equal(lease.delivery,delivery);
  assert.match(lease.token,/^[0-9a-f-]{36}$/);
  assert(Number.isSafeInteger(lease.issuedAt));
  assert.equal(lease.expiresAt,Math.min(deadline,lease.issuedAt+maxLeaseMs));
 }
}

export function verifyWorker(packet,binding,task,lease,encoder,now){
 const row=checkSemanticPacket(packetCheck(unwrap(packet),{...binding,phase:'worker',slot:task.id,role:task.role,model:task.model}),encoder);
 assert.equal(row.group,task.group);
 assert.equal(row.runAttempt,binding.runAttempt);
 assert.deepEqual(row.lease,lease);
 assert(Number.isSafeInteger(row.completedAt)&&row.completedAt>=lease.issuedAt&&row.completedAt<=now);
 if(row.completedAt>=lease.expiresAt)return 'expired';
 return row.accepted?'accepted':row.failed?'failed':'rejected';
}

export function admitPackets(packets,binding,task,lease,encoder,now){
 if(!packets.length)return {status:'missing'};
 const unique=new Map(packets.map(packet=>[packet.sha256,packet]));
 try{
  const checked=packets.map(packet=>verifyWorker(packet,binding,task,lease,encoder,now));
  if(unique.size!==1)return {status:'invalid'};
  return checked[0]==='accepted'?{status:'accepted',packet:packets[0]}:{status:checked[0]};
 }catch{return {status:'invalid'};}
}

export function replacementJobs(jobs,initial){
 const pending=new Set(initial.filter(row=>retryable.has(row.status)).map(row=>row.slot));
 return jobs.map(job=>({...job,tasks:job.tasks.filter(slot=>pending.has(slot))})).filter(job=>job.tasks.length);
}

export function finalizedWorkers(binding,tasks,initial,replacements){
 assert.deepEqual(initial.map(row=>row.slot),tasks.map(t=>t.id));
 const retry=new Map(replacements.map(row=>[row.slot,row]));
 assert.equal(retry.size,replacements.length);
 const slots=initial.map(row=>{
  const replacement=retry.get(row.slot);
  if(!replacement)return row;
  assert(retryable.has(row.status),'conflicting completion');
  retry.delete(row.slot);
  return {...replacement,firstStatus:row.status};
 });
 assert.equal(retry.size,0);
 return wrap({schema:'neuralmesh-chat-accepted-v1',...binding,slots});
}
