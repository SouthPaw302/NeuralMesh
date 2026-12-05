import {test} from 'node:test';
import assert from 'node:assert/strict';
import {conversationPrompt,workingHistory,permittedConversationRecords} from './memory-boundary.mjs';
import {rankRecords} from './brain-lookup.mjs';
import {choose,needsBrain} from './cloud-executive.mjs';
import {meshTier} from './mesh-chat-contract.mjs';
import {brainSearch} from './brain-intent.mjs';
const q={mode:'auto',message:'How did life come to exist on Earth?',context:'',history:[]};
test('ordinary prompt refuses all non-general archive categories even on a poisoned candidate list',()=>{
 const rows=['project-knowledge','history','owner-memory','reviewed-lesson','general'].map(category=>({category,title:category,body:category==='general'?'water chemistry':'CANARY-'+category,confidence:'manual-review'}));
 assert.equal(permittedConversationRecords(rows).length,1);const prompt=conversationPrompt(q,rows);assert.match(prompt,/water chemistry/);assert.doesNotMatch(prompt,/CANARY/);
});
test('explicit archive views cannot enter future working history',()=>{
 const h=[{role:'user',content:'Second Brain: development: phases'},{role:'assistant',content:'CANARY'},{role:'user',content:'Why does ice float?'},{role:'assistant',content:'It is less dense.'}];
 const followup=conversationPrompt({...q,message:'Why?',history:h});
 assert.equal(workingHistory(h).length,2);assert.doesNotMatch(followup,/CANARY/);assert.match(followup,/less dense/);
});
test('automatic ranking rejects lexical-only or failed embeddings',async()=>{
 const v=(a,b)=>[a,b,...Array(382).fill(0)];const rows=[{id:'bad',title:'life',body:'unrelated',lexical:true,vector:v(0,1)}];
 assert.equal((await rankRecords(rows,'life',async()=>v(1,0),v(1,0),{strict:true})).records.length,0);
 assert.equal((await rankRecords(rows,'life',async()=>{throw Error()},null,{strict:true})).records.length,0);
});
test('name questions bypass memory and mesh; archive opt-in explicit; natural recall restores brain',()=>{
 for(const message of ['ok so what is your name?','What is your name, and what do you know about yourself?']){const request={...q,message};assert.equal(choose(request,null).role,'identity');assert.equal(meshTier(request),0);assert.equal(needsBrain(request),false);}
 assert.equal(brainSearch({message:'Second Brain: ice'}).purpose,'reference');assert.equal(brainSearch({message:'Second Brain: development: stages'}).purpose,'development');assert.equal(needsBrain({...q,message:'What did I tell you about my computer?'}),true);
});
