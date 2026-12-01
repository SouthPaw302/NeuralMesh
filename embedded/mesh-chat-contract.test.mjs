import {test} from 'node:test';
import assert from 'node:assert/strict';
import {meshRequest,meshTier,slots,slotsFor,reviewers,reviewersFor,synthesisRoles,packetCheck,selectPeers,completeText,syntheticGate,exampleText,rankCandidates} from './mesh-chat-contract.mjs';
const q=message=>({mode:'auto',message,context:'',history:[]});
test('existing entry point uses twenty different cognitive tasks',()=>{
 assert.equal(meshRequest(q('Can simple components exhibit collective intelligence?')),true);
 assert.equal(meshRequest(q('Calculate 7 times 9')),false);
 assert.equal(meshRequest(q('Second Brain: graph')),false);
 assert.equal(meshRequest({...q('Write Python code'),mode:'coding'}),false);
 assert.equal(new Set(slots.map(x=>x.id)).size,20);assert.equal(new Set(slots.map(x=>x.instruction)).size,20);
 assert.equal(new Set(slots.map(x=>x.group)).size,5);assert.equal(reviewers.length,4);
});
test('semantic peer selection preserves group diversity',()=>{
 const rows=slots.map(x=>({...x,slot:x.id,accepted:true,vector:[1,0]}));
 const peers=selectPeers(rows,[1,0]);assert.equal(peers.length,8);assert.equal(new Set(peers.map(x=>x.group)).size,5);
});
test('bind worker identity, model, plan, request and phase',()=>{
 const p={schema:'neuralmesh-chat-packet-v1',run:'1',commit:'a',request:'r',planHash:'h',phase:'worker',slot:'00',role:'coding',model:'m',text:'A contribution.',accepted:true,ms:10};
 const b={run:'1',commit:'a',id:'r',planHash:'h',phase:'worker',slot:'00',role:'coding',model:'m'};
 assert.equal(packetCheck(p,b),p);assert.throws(()=>packetCheck({...p,slot:'01'},b));assert.throws(()=>packetCheck({...p,planHash:'bad'},b));
});
test('reject filler and check substantive example',()=>{
 assert.equal(completeText('I am glad I could help. Let me know if you have questions.'),'');
 assert.equal(completeText('Heat transfers from a hand. A spoon feels'),'Heat transfers from a hand.');
 assert.equal(syntheticGate('Yes, ants cooperate through local interactions and collectively find food.'),true);
 assert.equal(syntheticGate('Yes, intelligence is an interesting idea.'),false);
});

test('ordinary social chat and simple specialist tasks do not invoke the full mesh',()=>{
 for(const message of ['Hello!','How are you?','Thank you.','What is an ecosystem?','Calculate 8 times 9','Translate to English: Hola','Write a Python function to sort a list.'])assert.equal(meshTier(q(message)),0,message);
 assert.equal(meshTier(q('Why is the sky blue?')),8);
 assert.equal(slotsFor(q('Why is the sky blue?')).length,8);
 assert.equal(meshTier(q('Can simple components exhibit collective intelligence? Explain with an example.')),20);
 assert.equal(slotsFor(q('Can simple components exhibit collective intelligence? Explain with an example.')).length,20);
 assert.equal(meshTier({...q('Explain this document.'),context:'A source passage.'}),20);
});
test('phrasing and length alone do not increase mesh capacity',()=>{
 for(const message of ['Which model are you running?','Explain what a checksum is.','What is an ecosystem? Please keep the definition suitable for a reader who is just starting to learn the topic.','Translate into French: Hola']){
  assert.equal(meshTier(q(message)),0,message);
 }
 for(const message of ['Why is the sky blue?','Analyze why the sky is blue.','Explain why the sky is blue in depth.','Why is the sky blue? '+ 'Please explain the same question in plain language. '.repeat(5)]){
  assert.equal(meshTier(q(message)),8,message);
 }
 assert.equal(meshTier(q('Why is the sky blue? Why are sunsets red?')),20);
});
test('examples must be separate substantive contributions',()=>{
 assert.equal(exampleText('For example, let me know if you have questions.'),'');
 assert.equal(exampleText('For example, I agree with you about collective intelligence.'),'');
 const x=exampleText('Ants follow and reinforce scent trails until the colony finds a shorter path to food.','Local interactions can produce complex collective behavior.','How can simple individuals exhibit collective intelligence?');
 assert.match(x,/^For example, ants/);
 assert.equal(exampleText('Simple individuals exhibit collective intelligence through their collective intelligence.','Simple individuals exhibit collective intelligence through their collective intelligence.',''),'');
});
test('candidate ranking uses peer and query similarity',()=>{
 const a={id:'a',text:'Relevant.',vector:[1,0]},b={id:'b',text:'Unrelated.',vector:[0,1]};
 assert.equal(rankCandidates([b,a],[1,0],[{accepted:true,vector:[1,0]}])[0].id,'a');
});

test('no mathematics model anywhere in a non-mathematical mesh',()=>{
 for(const prompt of ['Explain the history of mathematics with an example.','Why is the sky blue?','Evaluate the performance of our 20 runners.','Compare 2 AI architectures.','How does a neural network learn?']){
  const request=q(prompt);
  assert(!slotsFor(request).some(s=>s.role==='math'),prompt);
  assert(!reviewersFor(request).some(s=>s.role==='math'),prompt);
  assert(!synthesisRoles(request).includes('math'),prompt);
 }
 assert(synthesisRoles({...q('Solve x^2 = 49'),mode:'math'}).includes('math'));
});
