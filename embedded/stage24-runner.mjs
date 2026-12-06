import assert from 'node:assert/strict';
import os from 'node:os';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Store,read,save,work,verifyReceipt,LEASE_MS} from './operational-runtime.mjs';
import {schedule,normalizeResourceTask} from './resource-allocation.mjs';
import {lock,loadModel,encode} from './cognitive-router.mjs';
import {wrap,unwrap} from './experiential-memory.mjs';
const [mode,dir,slot]=process.argv.slice(2);
const run=process.env.GITHUB_RUN_ID,commit=process.env.GITHUB_SHA;
assert(run&&/^[a-f0-9]{40}$/.test(commit),'GitHub runner required');
const db=path.join(dir,'queue.db'),file=(name)=>path.join(dir,name);
const input={id:'stage24-public-embedding',priority:'normal',instruction:'Create a normalized semantic vector',text:'A small observatory measures light from distant stars.'};
const base=await read('memory/snapshot-v3.json');
const role='embedding',time=1000000;
async function resources(id){
 assert(['a','b'].includes(id));
 const disk=await fs.statfs(dir);
 return {slot:id,run,commit,arch:os.arch(),platform:os.platform(),cpus:os.availableParallelism(),ram:os.totalmem(),free:os.freemem(),disk:disk.bavail*disk.bsize,roles:[role],model:lock.embedding,proposedTask:input.id,measuredAt:Date.now()};
}
function eligible(row){
 assert.equal(row.run,run);assert.equal(row.commit,commit);
 assert(['a','b'].includes(row.slot));assert.deepEqual(row.model,lock.embedding);
 assert(row.cpus>0&&row.ram>0&&row.free>0&&row.disk>0);
 return row.roles.includes(role)&&row.free>=256*1024*1024+lock.embedding.bytes&&row.disk>=2*lock.embedding.bytes;
}
if(mode==='advertise'){
 await fs.mkdir(dir,{recursive:true});
 const r=await resources(slot);
 await save(file('advert-'+slot+'.json'),wrap(r));
 console.log(JSON.stringify(r));
}else if(mode==='claim'){
 const peers=[];
 for(const id of ['a','b'])peers.push(unwrap(await read(file('advert-'+id+'.json'))));
 assert.equal(new Set(peers.map(p=>p.slot)).size,2);
 const available=peers.filter(eligible).sort((a,b)=>b.free-a.free||a.slot.localeCompare(b.slot));
 assert.equal(available.length,2);
 const pipe=await loadModel(role);let vector;
 try{vector=await encode(pipe,input.instruction);}finally{await pipe.dispose();}
 const limits={workers:available.length,totalBytes:lock.embedding.bytes*available.length,jobBytes:Math.min(...available.map(p=>p.free-256*1024*1024)),workUnits:4096,batch:1};
 const allocation=schedule([{task:normalizeResourceTask(input,role),role,vector}],limits);
 assert.equal(allocation.jobs.length,1);
 assert.equal(allocation.deferred.length,0);
 const store=new Store(db);
 try{
  store.init(base);store.submit({id:input.id,clauses:[{specialist:role,instruction:input.instruction,text:input.text}]});
  const first=store.claim(time);assert(first);assert.equal(store.claim(time),null);
  await save(file('first.json'),first);
 }finally{store.close();}
 await save(file('registry.json'),{run,commit,available,allocation,leaseClock:'controlled test clock',selected:available[0].slot,replacement:available[1].slot});
}else if(mode==='work-first'||mode==='work-retry'){
 const ticket=await read(file(mode==='work-first'?'first.json':'retry.json'));
 const registry=await read(file('registry.json'));
 const actual=await resources(mode==='work-first'?registry.selected:registry.replacement);
 assert(eligible(actual));
 const start=performance.now(),receipt=await work(ticket);
 await save(file(mode==='work-first'?'late.json':'replacement.json'),{receipt,actual,job:process.env.GITHUB_JOB,elapsedMs:performance.now()-start});
 console.log(JSON.stringify({delivery:ticket.payload.delivery,run,commit}));
}else if(mode==='reclaim'){
 const store=new Store(db);
 try{
  const first=await read(file('first.json')),late=(await read(file('late.json'))).receipt;
  verifyReceipt(first,late);
  const retry=store.claim(time+LEASE_MS+1);
  assert.equal(retry.payload.delivery,2);
  assert.notEqual(retry.payload.token,first.payload.token);
  assert.throws(()=>store.finish(first,late,time+LEASE_MS+2),/stale lease/);
  await save(file('retry.json'),retry);
 }finally{store.close();}
}else if(mode==='verify'){
 const first=await read(file('first.json')),retry=await read(file('retry.json'));
 const late=await read(file('late.json')),replacement=await read(file('replacement.json'));
 const a=verifyReceipt(first,late.receipt),b=verifyReceipt(retry,replacement.receipt);
 for(const p of [a,b]){assert.equal(p.source.run,run);assert.equal(p.source.commit,commit);}
 assert(eligible(late.actual)&&eligible(replacement.actual));assert.notEqual(late.job,replacement.job);
 const x=unwrap(a.outputs[0].packet).native,y=unwrap(b.outputs[0].packet).native;
 const maxDifference=Math.max(...x.map((v,i)=>Math.abs(v-y[i])));
 assert(maxDifference<1e-4);
 const store=new Store(db);
 try{
  assert.throws(()=>store.finish(first,late.receipt,time+LEASE_MS+3),/stale lease/);
  assert.equal(store.finish(retry,replacement.receipt,time+LEASE_MS+3).duplicate,false);
  assert.equal(store.finish(retry,replacement.receipt,time+LEASE_MS+4).duplicate,true);
  assert.throws(()=>store.finish(first,late.receipt,time+LEASE_MS+5),/conflicting completion/);
  const state=store.read();
  assert.equal(state.jobs[0].deliveries,2);
  assert.equal(state.memory.records.length,base.records.length+1);
  assert.deepEqual(state.memory.records.slice(0,base.records.length),base.records);
  const registry=await read(file('registry.json'));
  const metrics={schema:'stage24-runner-pilot-v1',run,commit,measuredAdvertisements:registry.available.length,stage17Jobs:registry.allocation.jobs.length,attempts:2,acceptedResults:1,staleRejected:true,duplicateIdempotent:true,maxDifference,baselineMs:late.elapsedMs,replacementMs:replacement.elapsedMs,workerMeasurements:[late.actual,replacement.actual].map(({slot,arch,cpus,ram,free,disk})=>({slot,arch,cpus,ram,free,disk})),clock:'controlled lease clock; separate runner jobs, artifact handoff, no live peer transport'};
  await save(file('runner-metrics.json'),metrics);console.log(JSON.stringify(metrics));
 }finally{store.close();}
}else throw Error('Unknown pilot operation');
