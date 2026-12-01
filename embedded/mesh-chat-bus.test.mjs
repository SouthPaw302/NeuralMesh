import {test} from 'node:test';
import assert from 'node:assert/strict';
import {checkSemanticPacket,initialReviewers,quorumDecision,unitVector,workerCoverage,explicitPolarity} from './mesh-chat-bus.mjs';
const v=(i=0)=>Array.from({length:384},(_,j)=>j===i?1:0);
const q=message=>({mode:'auto',message,context:'',history:[]});
const groups=['intent','reason','knowledge','application','critique'];
const rows=Array.from({length:8},(_,i)=>({slot:String(i),group:groups[i%5],accepted:true,vector:v(),text:'Useful contribution.'}));
const review=(slot,role,text,vector=v(),accepted=true)=>({slot,role,text,vector,accepted});
test('shared vectors must have a pinned encoder and finite normalized 384D values',()=>{
 const p={encoder:'locked',accepted:true,text:'Useful contribution.',vector:v()};
 assert.equal(checkSemanticPacket(p,'locked'),p);assert(unitVector(v()));
 assert.throws(()=>checkSemanticPacket({...p,encoder:'other'},'locked'));
 assert.throws(()=>checkSemanticPacket({...p,vector:v().slice(1)},'locked'));
 assert.throws(()=>checkSemanticPacket({...p,vector:Array(384).fill(1)},'locked'));
 assert.throws(()=>checkSemanticPacket({...p,vector:null},'locked'));
 assert.throws(()=>checkSemanticPacket({...p,accepted:false},'locked'));
 assert.doesNotThrow(()=>checkSemanticPacket({encoder:'locked',accepted:false,text:'',vector:null},'locked'));
});
test('initial review wave is smaller but diverse, retains full worker capacity',()=>{
 assert.deepEqual(initialReviewers(q('Why is the sky blue?')).map(x=>x.id),['0','3']);
 assert.deepEqual(initialReviewers(q('Compare battery technologies and give an example.')).map(x=>x.id),['0','2','3']);
 assert.equal(new Set(initialReviewers(q('Why is the sky blue?')).map(x=>x.role)).size,2);
});
test('healthy quorum avoids additional reviews; weak coverage never becomes a false success',()=>{
 const req=q('Can components work collectively?');
 const reviews=[review('0','coding','Yes, components cooperate.'),review('3','generation','Yes, they coordinate.')];
 assert.equal(quorumDecision(req,rows,reviews,v()).next,null);
 assert.deepEqual(quorumDecision(req,rows,reviews,v()).reasons,[]);
 assert(workerCoverage(rows).adequate);
 const missing=rows.map(x=>x.group==='reason'?{...x,accepted:false}:x);
 const result=quorumDecision(req,missing,reviews,v());assert(!result.coverage.adequate);assert.equal(result.next,null);
 assert(result.reasons.includes('insufficient-worker-coverage'));
});
test('missing, unrelated or explicitly contradictory reviews escalate within four slots',()=>{
 const req=q('Can components work collectively?'),a=review('0','coding','Yes, components cooperate.');
 assert.equal(quorumDecision(req,rows,[a],v()).next,'1');
 let result=quorumDecision(req,rows,[a,review('3','generation','No, they do not.')],v());
 assert(result.reasons.includes('opposite-explicit-polarity'));assert(result.next);
 result=quorumDecision(req,rows,[a,review('3','generation','Unrelated.',v(1))],v());
 assert(result.reasons.includes('low-review-agreement'));assert(result.reasons.includes('low-topic-relevance'));assert(result.next);
 result=quorumDecision(req,rows,[a,review('1','generation','No, they do not.'),review('2','coding','Unknown.'),review('3','generation','No, they do not.')],v());
 assert(result.exhausted);assert.equal(result.next,null);
 assert.equal(explicitPolarity('Explain the system.','No, not always.'),0);
});
test('example-specific reviewer is not used as independent core consensus',()=>{
 const req=q('Can components work collectively? Explain with an example.');
 const reviews=[review('0','coding','Yes, they cooperate.'),review('2','coding','For example, ants follow trails.',v(1)),review('3','generation','Yes, they coordinate.')];
 assert.deepEqual(quorumDecision(req,rows,reviews,v()).reasons,[]);
});
