import {test} from 'node:test';import assert from 'node:assert/strict';import {validate} from '../cloud/lib/protocol.mjs';
import {readFileSync} from 'node:fs';
import {choose,logic,explicitFact,quality,cleanHistory,topicFlag,needsBrain,needsModels,publicIdentity} from './cloud-executive.mjs';
const q={mode:'auto',context:'',message:'Explain a flower.'};
test('conversation is not raw embeddings/entities',()=>{assert.equal(choose(q,'embedding').role,'generation');assert.equal(choose({...q,message:'Return a semantic vector'},'generation').role,'embedding');assert.equal(choose({...q,message:'Translate to English: Hola'},'entities').role,'translation');assert.equal(choose({...q,message:'Write a Python function to sort numbers'},'embedding').role,'coding');assert.equal(choose({...q,message:'Remember this: Salt is white.'},'entities').role,'memory-write');assert.equal(explicitFact('Remember this: Salt is white.'),'Salt is white.');assert.equal(choose({...q,message:'What do you remember about salt?'},'entities').role,'memory-read');});
test('generic deduction and quality control',()=>{assert.match(logic('All cats are mammals. Some mammals can swim. Does that mean some cats must be able to swim?'),/^No/);assert.equal(logic('All cats are mammals. Some birds can swim. Does that mean some dogs must be able to fly?'),null);assert(quality('This is a repeated phrase. '.repeat(5),'generation').includes('repetition'));assert.equal(cleanHistory([{role:'assistant',content:'{"vector":[1]}'},{role:'user',content:'hello'}]).length,1);});
test('memory and feedback validated before dispatch',()=>{const id='01234567-0123-4123-8123-0123456789ab',r={id,mode:'auto',message:'hello',context:'',history:[]};assert.doesNotThrow(()=>validate({...r,memory:[{id,text:'fact'}],feedback:[{id,text:'question',role:'generation'}]}));assert.throws(()=>validate({...r,memory:[{id,text:'x'.repeat(501)}]}));assert.throws(()=>validate({...r,feedback:[{id,text:'x',role:'shell'}]}));});

test('topic gate rejects unrelated but fluent fallback',()=>{assert.deepEqual(topicFlag('Explain what a neural network is in simple terms.','A decimal has a decimal point.'),['topic-not-addressed']);assert.deepEqual(topicFlag('Explain what a neural network is in simple terms.','A neural network learns patterns from examples.'),[]);});

test('identity paraphrases describe the pinned executive without model or Drive work',()=>{
 const cortex=JSON.parse(readFileSync(new URL('./cortex-executive-lock.json',import.meta.url),'utf8'));
 for(const message of ['Who are you?','What is NeuralMesh?','Which model are you running?','What AI model do you use?','How does NeuralMesh work?','What can you do?']){
  const request={...q,message,feedback:[{role:'coding'}]};
  assert.equal(choose(request,'coding').role,'identity',message);
  assert.equal(needsModels(request),false,message);
  assert.equal(needsBrain(request),false,message);
 }
 assert.equal(choose({...q,message:'Which model are you recommending for this task?'},null).role,'generation');
 assert(publicIdentity.includes(cortex.repo));
 assert(publicIdentity.includes(cortex.revision));
});

test('the dedicated translator is used for its configured direction',()=>{
 for(const message of ['Translate to English: Hola','Translate from Spanish into English: Hola','Traduce al inglés: Hola']){
  assert.equal(choose({...q,message},null).role,'translation',message);
 }
 for(const message of ['Translate into French: Hola','Translate from French to English: Bonjour','Traduce a francés: Hola']){
  for(const mode of ['auto','translation']){
   const request={...q,mode,message};
   assert.equal(choose(request,'translation').reason,'translation-language-pair',message);
   assert.equal(needsBrain(request),false,message);
  }
 }
 assert.equal(choose({...q,mode:'translation',message:'Hola'},null).role,'translation');
});
