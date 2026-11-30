import {test} from 'node:test';
import assert from 'node:assert/strict';
import {meshRequest,slots,reviewers,packetCheck,selectPeers,completeText,syntheticGate} from './mesh-chat-contract.mjs';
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
