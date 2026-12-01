import {test} from 'node:test';
import assert from 'node:assert/strict';
import {cortexNotes,chooseCortex} from './mesh-chat-cortex.mjs';
const v=Array.from({length:384},(_,i)=>i===0?1:0);
const q={message:'Can parts work together?',context:'',history:[],mode:'auto'};
test('Cortex retains distinct useful group provenance and filters meta replies',()=>{
 const rows=[{slot:'01',group:'intent',accepted:true,text:'The question is asking about parts.',vector:v},{slot:'04',group:'reason',accepted:true,text:'Parts coordinate by exchanging signals.',vector:v},{slot:'12',group:'application',accepted:true,text:'A sensor and controller cooperate.',vector:v}];
 const x=cortexNotes(q,rows,[],v);assert.deepEqual(x.slots,['04','12']);assert.match(x.text,/application 12/);
});
test('Cortex does not silently choose conflicting complete candidates',()=>{
 const independent={text:'Yes, parts can work together.',flags:[]};
 assert.deepEqual(chooseCortex(q,independent,{text:'No, parts cannot work together.',flags:[]}),{winner:independent,reason:'cortex-disagreement'});
 assert.equal(chooseCortex(q,independent,{text:'',flags:['empty']}).reason,'independent-fallback');
 assert.equal(chooseCortex(q,independent,{text:'Yes, parts can work together through local signals.',flags:[]}).winner,independent);
});
test('assistance can add sourced statements while unsupported changes keep the independent result',()=>{
 const independent={text:'Yes, parts can work together.',flags:[]};
 const assisted={text:independent.text+' Each component exchanges one signal.',flags:[]};
 assert.deepEqual(chooseCortex(q,independent,assisted,{sources:['Each component exchanges one signal.']}),{winner:assisted,reason:'supported-assisted'});
 assert.equal(chooseCortex(q,independent,assisted,{sources:['Each component never exchanges one signal.']}).winner,independent);
 assert.equal(chooseCortex(q,independent,{...assisted,text:assisted.text+' All ants are blind.'},{sources:['Each component exchanges one signal.']}).winner,independent);
 assert.equal(chooseCortex(q,independent,{...assisted,text:'Yes. The reading was 2.'},{sources:['The reading was -2.']}).winner,independent);
});
