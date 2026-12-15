import test from 'node:test';
import assert from 'node:assert/strict';
import {wrap} from './computation-primitives.mjs';
import {seal,key} from '../cloud/lib/protocol.mjs';
import {resolveCacheRoles,readCachePlan} from './mesh-chat-cache-roles.mjs';
import {issueLeases,replacementJobs} from './mesh-chat-operations.mjs';
import {liveEligible,latencyReport} from './mesh-chat-live-gate.mjs';
const q={mode:'auto',message:'Explain with an example.',context:'',history:[]},jobs=[{id:'worker-00',tasks:['00','01']},{id:'worker-01',tasks:['02']}],now=Date.now();
const p={schema:'neuralmesh-chat-plan-v2',run:'100',commit:'a'.repeat(40),id:'01234567-0123-4123-8123-0123456789ab',runAttempt:1,q,tasks:[{id:'00',role:'generation'},{id:'01',role:'coding'},{id:'02',role:'coding'}],allocation:{jobs},leases:issueLeases(jobs,1,now,now+600000),deadline:now+600000,reviewSlots:['0','2','3']},plan=wrap(p);
test('local role selection uses authenticated allocation, not a job output',()=>{
 assert.deepEqual(resolveCacheRoles(plan,'worker','worker-00'),['embedding','generation','coding']);
 assert.deepEqual(resolveCacheRoles(plan,'control','02'),['embedding','coding']);
 assert.deepEqual(resolveCacheRoles(plan,'review','0'),['embedding','coding']);
 assert.deepEqual(resolveCacheRoles(plan,'synthesis'),['embedding']);
 assert.throws(()=>resolveCacheRoles(plan,'worker','worker-99'));
 assert.throws(()=>resolveCacheRoles(plan,'review','1'));
});
test('retry selection restores only roles for still-missing work and verifies plan binding',()=>{
 const initial=[{slot:'00',status:'accepted'},{slot:'01',status:'missing'},{slot:'02',status:'accepted'}],rjobs=replacementJobs(jobs,initial);
 const r={schema:'neuralmesh-chat-retry-v1',run:p.run,commit:p.commit,id:p.id,runAttempt:1,planHash:plan.sha256,initial,jobs:rjobs,leases:issueLeases(rjobs,2,now,p.deadline)};
 assert.deepEqual(resolveCacheRoles(plan,'replacement','worker-00',wrap(r)),['embedding','coding']);
 assert.throws(()=>resolveCacheRoles(plan,'replacement','worker-00',wrap({...r,planHash:'bad'})));
});
test('real encrypted plan opens without any public role-map outputs; tampering and wrong run rejected',async()=>{
 const secret='ab'.repeat(32),env={MESH_SYNTHETIC:'false',MESH_REQUEST_ID:p.id,NEURALMESH_BRIDGE_KEY:secret,GITHUB_RUN_ID:p.run,GITHUB_SHA:p.commit,GITHUB_RUN_ATTEMPT:'1',RUNNER_TEMP:'/unused',CACHE_PHASE:'worker',CACHE_TARGET:'worker-00'};
 const encrypted=seal(plan,key(secret),p.id,'mesh-chat-'+p.run+'-'+p.commit+'-1-plan');
 assert.deepEqual(await readCachePlan({env,readFile:async()=>encrypted}),['embedding','generation','coding']);
 await assert.rejects(readCachePlan({env:{...env,GITHUB_RUN_ID:'101'},readFile:async()=>encrypted}));
 await assert.rejects(readCachePlan({env,readFile:async()=>encrypted.slice(0,-10)}));
});
const row={label:'candidate',status:'success',qualityPass:true,planned:20,assigned:20,jobs:10,manifest:true,origin:'analytical-cortex',groups:5,coverage:true,accepted:19,completedSlots:20,selected:4,assistedMs:6000,wallMs:150000,telemetry:{manifestAvailable:true,plannedSlots:20,assignedSlots:20,acceptedSlots:19,expectedJobs:10,receivedJobs:10,missingJobs:0,receivedPacketFiles:20,metricsFiles:10}};
test('empty swarm, missing packets and independent fallback cannot pass latency qualification',()=>{
 assert(liveEligible(row));
 for(const x of [{accepted:0},{origin:'independent-cortex'},{groups:4},{completedSlots:19},{selected:0},{telemetry:{...row.telemetry,missingJobs:10}},{telemetry:{...row.telemetry,metricsFiles:0}},{telemetry:{...row.telemetry,acceptedSlots:0}}])assert(!liveEligible({...row,...x}));
 const baseline={...row,label:'baseline',wallMs:250000,telemetry:undefined};
 assert(latencyReport([baseline,row,row,baseline]).pass);
 const invalid=latencyReport([baseline,{...row,accepted:0},row,baseline]);
 assert.equal(invalid.pass,false);assert.equal(invalid.reduction,null);
});

test('common path finalizes before review and retry path retains its finalizer',async()=>{
 const {readFile}=await import('node:fs/promises');
 const workflow=await readFile(new URL('../.github/workflows/stage21-chat.yml',import.meta.url),'utf8');
 const rt=await readFile(new URL('./mesh-chat-runtime.mjs',import.meta.url),'utf8');
 const retry=workflow.slice(workflow.indexOf('  mesh-retry-plan:'),workflow.indexOf('  mesh-replacements:'));
 const accept=workflow.slice(workflow.indexOf('  mesh-accept:'),workflow.indexOf('  mesh-review:'));
 const review=workflow.slice(workflow.indexOf('  mesh-review:'),workflow.indexOf('  mesh-synthesis:'));
 const synthesis=workflow.slice(workflow.indexOf('  mesh-synthesis:'));
 assert.match(rt,/if\(!jobs\.length\)await acceptWorkers\(\)/);
 assert.match(retry,/steps\.retry\.outputs\.jobs == '\[\]'/);
 assert.match(retry,/name: mesh-accepted-/);
 assert.match(accept,/needs\.mesh-retry-plan\.outputs\.jobs != '\[\]'/);
 assert.match(review,/needs\.mesh-retry-plan\.outputs\.review == 'true'/);
 assert.match(review,/needs\.mesh-accept\.outputs\.review == 'true'/);
 for(const gate of [retry,accept])assert(!gate.includes('stage26-cache'));
 assert(!synthesis.includes("cortex: 'true'"));
 assert(!workflow.includes('run: node mesh-chat-runtime.mjs warm-plan'));
});
