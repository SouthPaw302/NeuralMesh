import test from 'node:test';
import assert from 'node:assert/strict';
import {makeExperience,validateExperience} from './experience.mjs';
import {key} from './protocol.mjs';
import {packExperience,unpackExperience} from '../../embedded/experience-journal.mjs';
const q={id:'01234567-0123-4123-8123-0123456789ab',issued:Date.now(),message:'What is 2+3?',context:'omitted context',history:[{content:'omitted history'}],recordExperience:true},k=key('ab'.repeat(32));
test('journal authenticates bounded experience and omits context',()=>{
 const x=makeExperience(q,{role:'arithmetic',output:'5'},'runner');assert.equal(x.answer,'5');assert.equal(x.status,'completed');
 const raw=packExperience(x,k);assert(!raw.includes(q.message));assert.deepEqual(unpackExperience(raw,k),x);assert.throws(()=>unpackExperience(raw,key('bc'.repeat(32))));
 assert(!JSON.stringify(x).includes('omitted'));assert.equal(makeExperience({...q,recordExperience:false},{},'mesh'),null);
 assert.equal(makeExperience({...q,recordExperience:undefined},{},'mesh'),null);
});
test('recognized credentials and raw vectors omitted',()=>{
 const x=makeExperience({...q,message:'password: example-secret-value'},{role:'generation',output:'Here it is'},'mesh');assert.equal(x.status,'redacted');assert(!JSON.stringify(x).includes('example-secret-value'));
 assert.throws(()=>validateExperience({...x,question:'api key: example'}));
 assert.match(makeExperience(q,{role:'embedding',output:{vector:[1,2]}},'browser').answer,/raw vector omitted/);
 assert.equal(makeExperience(q,{role:'generation',output:'no',quality:['rejected']},'runner').status,'rejected');
});
test('intake rejects arbitrary fields',()=>{
 const x=makeExperience(q,{role:'generation',output:'A prior model answer'},'mesh');
 assert.throws(()=>validateExperience({...x,token:'not allowed'}));assert.throws(()=>validateExperience({...x,origin:'external'}));
});
test('automatic journals omit source-backed answers',()=>{
 const source='The private archive contains the cobalt report.';
 const extracted=makeExperience({...q,context:source},{role:'reasoning',output:{answer:'cobalt report'}},'runner');
 const recalled=makeExperience({...q,context:''},{role:'generation',output:source,recalled:1},'mesh');
 for(const x of [extracted,recalled]){
  assert.equal(x.status,'completed');assert.match(x.answer,/text omitted/);
  assert.doesNotMatch(JSON.stringify(x),/cobalt report/);
 }
});
