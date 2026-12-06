import assert from 'node:assert/strict';
import {mkdtemp,rm,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {test} from 'node:test';
import {wrap} from './computation-primitives.mjs';
import {quorumDecision,workerCoverage} from './mesh-chat-bus.mjs';
import {meshPolicy} from './mesh-chat-contract.mjs';
import {chooseCortex} from './mesh-chat-cortex.mjs';
import {issueLeases,verifyLeases,admitPackets,replacementJobs,finalizedWorkers} from './mesh-chat-operations.mjs';
import {writeEvidence,verifyEvidence} from './stage25-evidence.mjs';

const binding={run:'5',commit:'a'.repeat(40),id:'request',runAttempt:2,planHash:'b'.repeat(64)};
const task={id:'00',role:'coding',group:'reason',model:'locked-model'};
const jobs=[{id:'worker-00',tasks:[task.id]}];
const encoder='locked-encoder';
const deadline=60_000;
const [first]=issueLeases(jobs,1,100,deadline);
const [retry]=issueLeases(jobs,2,300,deadline);
const vector=[1,...Array(383).fill(0)];
const packet=(lease,fields={})=>wrap({schema:'neuralmesh-chat-packet-v1',run:binding.run,commit:binding.commit,request:binding.id,runAttempt:binding.runAttempt,planHash:binding.planHash,phase:'worker',slot:task.id,role:task.role,model:task.model,group:task.group,encoder,completedAt:lease.issuedAt+5,lease,accepted:true,text:'Compare identical workloads.',vector,ms:5,...fields});
const admit=(packets,lease=first)=>admitPackets(packets,binding,task,lease,encoder,deadline+1);

test('only one replacement is issued for a failed or missing slot',()=>{
 const missing={slot:task.id,delivery:1,...admit([])};
 assert.equal(missing.status,'missing');
 const selected=replacementJobs(jobs,[missing]);
 assert.deepEqual(selected,jobs);
 verifyLeases([retry],selected,2,deadline);
 assert.notEqual(first.token,retry.token);
 assert.equal(admit([packet(first)],retry).status,'invalid');
 const replacement={slot:task.id,delivery:2,...admit([packet(retry)],retry)};
 const manifest=finalizedWorkers(binding,[task],[missing],[replacement]);
 assert.equal(manifest.payload.slots[0].status,'accepted');
 assert.equal(manifest.payload.slots[0].firstStatus,'missing');
 assert.throws(()=>finalizedWorkers(binding,[task],[{...missing,status:'accepted'}],[replacement]),/conflicting/);
 const exhausted=finalizedWorkers(binding,[task],[missing],[{slot:task.id,delivery:2,status:'failed'}]);
 assert.equal(exhausted.payload.slots[0].status,'failed');
 assert.throws(()=>issueLeases(jobs,3,500,deadline));
});

test('receipt admission checks attempts, model, deadline, corruption, and conflicts',()=>{
 const valid=packet(first);
 for(const fields of [{runAttempt:1},{planHash:'wrong'},{model:'wrong'},{vector:[1,2]},{completedAt:80}]){
  assert.equal(admit([packet(first,fields)]).status,'invalid');
 }
 assert.equal(admit([packet(first,{completedAt:deadline})]).status,'expired');
 assert.equal(admit([{...valid,sha256:'tampered'}]).status,'invalid');
 assert.equal(admit([valid,valid]).status,'accepted');
 assert.equal(admit([valid,packet(first,{text:'A conflicting contribution.'})]).status,'invalid');
 assert.equal(admit([packet(first,{text:'',accepted:false,vector:null,failed:true})]).status,'failed');
 assert.equal(admit([packet(first,{text:'',accepted:false,vector:null,failed:false})]).status,'rejected');
});

test('missing rows cannot shrink the worker quorum',()=>{
 const surviving=['intent','reason','knowledge','application','critique'].map(group=>({group,accepted:true}));
 assert.equal(workerCoverage(surviving,8).adequate,true);
 assert.equal(workerCoverage(surviving,20).adequate,false);
 assert.equal(workerCoverage(surviving.slice(1),5).adequate,false);
});

const q=(message,extra={})=>({message,mode:'auto',context:'',history:[],...extra});
test('ordinary requests use explicit policies with both cooperative capacities',()=>{
 for(const message of ['Hello!','Calculate 8 times 9','Second Brain: wiki-history: fixture','What is a queue?'])assert.deepEqual(meshPolicy(q(message)),{mode:'direct',tier:0});
 assert.deepEqual(meshPolicy(q('Compare one shared queue with two independent queues.')),{mode:'analytical',tier:8});
 assert.deepEqual(meshPolicy(q('Compare the tradeoffs between one shared queue and two independent queues.')),{mode:'analytical',tier:20});
 assert.equal(meshPolicy(q('How so?',{history:[{role:'user',content:'Compare these queues.'}]})).mode,'analytical');
 assert.equal(meshPolicy(q('Who supplied that part?')).mode,'evidence');
 assert.equal(meshPolicy(q('What did the document specify?',{context:'The document specifies cobalt.'})).mode,'evidence');
});

test('source-free assistance requires an analytical policy and a passing answer',()=>{
 const question=q('Compare shared and independent queues.');
 const baseline={text:'A shared queue keeps all tickets together.',flags:[]};
 const assisted={text:'A shared queue balances idle capacity. Independent queues isolate specialist work.',flags:[]};
 assert.equal(chooseCortex(question,baseline,assisted,{analytical:true}).winner,assisted);
 assert.equal(chooseCortex(question,baseline,assisted,{sources:[]}).winner,baseline);
 assert.equal(chooseCortex(question,baseline,{...assisted,flags:['unsupported-source-citation']},{analytical:true}).winner,baseline);
});

test('an off-topic review cannot overrule two relevant independent reviewers',()=>{
 const rows=['intent','reason','knowledge','application','critique'].map(group=>({group,accepted:true}));
 const reviews=[
  {slot:'0',role:'coding',accepted:true,text:'A shared queue pools capacity.',vector},
  {slot:'3',role:'generation',accepted:true,text:'A shared queue can spread load over idle workers.',vector},
  {slot:'1',role:'generation',accepted:true,text:'Plants need water.',vector:[0,1,...Array(382).fill(0)]}
 ];
 const question=q('Compare shared and independent queues.');
 assert(quorumDecision(question,rows,reviews,vector).reasons.includes('low-topic-relevance'));
 assert.deepEqual(quorumDecision(question,rows,reviews,vector,rows.length,{analytical:true}).reasons,[]);
 assert(quorumDecision(question,rows,reviews.slice(1),vector,rows.length,{analytical:true}).reasons.includes('insufficient-review-quorum'));
});

test('evidence verification rejects changes to the report and to its attached files',async t=>{
 const dir=await mkdtemp(join(tmpdir(),'mesh-checksum-'));
 t.after(()=>rm(dir,{recursive:true,force:true}));
 const asset=join(dir,'fixture.txt'),report=join(dir,'01-recovery.json');
 await writeFile(asset,'condition: missing worker\n');
 await writeEvidence(report,'pass',[asset]);
 assert.equal((await verifyEvidence(report)).status,'pass');
 await writeFile(asset,'changed');
 await assert.rejects(verifyEvidence(report),/asset checksum mismatch/);
 await writeFile(report,'changed');
 await assert.rejects(verifyEvidence(report),/manifest checksum mismatch/);
});
