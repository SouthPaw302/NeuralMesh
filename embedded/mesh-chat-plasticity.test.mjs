import {test} from 'node:test';
import assert from 'node:assert/strict';
import {exactReference,referenceHit,makeReflection,emptyCheckpoint,verifyCheckpoint,evaluatePlasticity} from './mesh-chat-plasticity.mjs';
import {buildSignals} from './mesh-chat-signals.mjs';
const q={mode:'auto',message:'What is the value of pump? Answer with the value only.',context:'pump: 40 psi\nvalve: 25 psi',history:[]};
const edgeA='evidence:coding:04<-reasoning:08',edgeB='evidence:coding:04<-reasoning:09';
const episode=(i,reverse=false)=>({id:'00000000-0000-4000-8000-'+String(i).padStart(12,'0'),reflection:{version:2,independent:'pass',assisted:'pass',quality:'accepted',verifiedOutcome:true,groups:[[{edge:edgeA,hit:reverse,strength:.8},{edge:edgeB,hit:!reverse,strength:.7}]]}});
test('independent literal reference only, abstain on unsupported free-form judgments',()=>{
 const ref=exactReference(q);assert.equal(referenceHit('40 psi',ref),true);assert.equal(referenceHit('Answer: 25 psi',ref),false);assert.equal(referenceHit('Probably 40 psi',ref),null);assert.equal(exactReference({...q,context:'pump: 40 psi\npump: 25 psi'}),null);assert.equal(exactReference({...q,message:'Explain the pump'}),null);
});
test('actual graph options supply independently scored peer candidates; normal chat has no labels',()=>{
 const v=Array.from({length:384},(_,i)=>Number(i===0));
 const tasks=[{id:'04',group:'reason',role:'coding',profile:'evidence',vector:v},{id:'08',group:'knowledge',role:'reasoning',profile:'evidence',vector:v},{id:'09',group:'knowledge',role:'reasoning',profile:'evidence',vector:v}];
 const rows=tasks.map(t=>({slot:t.id,group:t.group,role:t.role,accepted:true,vector:v,text:t.id==='08'?'25 psi':t.id==='09'?'40 psi':'I need to inspect the records.'}));
 const prior={checkpoint:'a'.repeat(64),affinity:Object.fromEntries(tasks.map(t=>[t.id,{coding:0,reasoning:0}]))};
 const g=buildSignals(q,tasks,rows,v,prior),rev=[{accepted:true,synapticTarget:'04'}],a=makeReflection(q,tasks,rows,rev,g,{flags:[]},{flags:[]},[],'40 psi');
 assert.equal(a.verifiedOutcome,true);
 assert.equal(a.groups.length,1);assert.equal(a.groups[0].find(x=>x.edge===edgeB).hit,true);
 const wrong=makeReflection(q,tasks,rows,rev,g,{flags:[]},{flags:[]},[],'25 psi');
 assert.equal(wrong.verifiedOutcome,false);assert.equal(wrong.groups.length,0);
 assert.equal(makeReflection(q,tasks,rows,rev,g,{flags:[]},{flags:[]},['rejected'],'40 psi').groups.length,0);
 assert.equal(makeReflection({...q,message:'Explain a pump'},tasks,rows,rev,g,{flags:[]},{flags:[]},[],'40 psi').groups.length,0);
 const learned=buildSignals(q,tasks,rows,v,{...prior,edgeStats:{[edgeA]:{wins:0,trials:6},[edgeB]:{wins:6,trials:6}}});
 assert.equal(learned.incoming['04'].find(x=>x.group==='knowledge').from,'09');
});
test('strict heldout improvement, replay prevention, retention, digest and rollback',()=>{
 const base=emptyCheckpoint(),episodes=Array.from({length:10},(_,i)=>episode(i));
 assert.equal(evaluatePlasticity(base,episodes.slice(0,9)).changed,false);
 const legacy=episodes.map(e=>{const {verifiedOutcome,...reflection}=e.reflection;return {...e,reflection:{...reflection,version:1}};});
 assert.equal(evaluatePlasticity(base,legacy).changed,false);
 const result=evaluatePlasticity(base,episodes),p=verifyCheckpoint(result.checkpoint);
 assert.deepEqual(p.metrics,{train:6,holdout:4,before:0,after:4,total:4,regressions:0,promoted:true});assert.equal(p.stats[edgeB].wins,6);
 assert.equal(evaluatePlasticity(result.checkpoint,episodes).changed,false);
 const conflicting=Array.from({length:10},(_,i)=>episode(i+10,i>=6));
 const rejected=evaluatePlasticity(base,conflicting);assert.equal(rejected.checkpoint.payload.metrics.promoted,false);assert.deepEqual(rejected.checkpoint.payload.stats,{});
 assert.throws(()=>verifyCheckpoint({...result.checkpoint,sha256:'0'.repeat(64)}));assert.deepEqual(verifyCheckpoint(base).stats,{});
});
