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
 assert.equal(chooseCortex(q,{text:'Yes, parts can work together.',flags:[]},{text:'No, parts cannot work together.',flags:[]}).reason,'cortex-disagreement');
 assert.equal(chooseCortex(q,{text:'Yes, parts can work together.',flags:[]},{text:'',flags:['empty']}).reason,'independent-fallback');
 assert.equal(chooseCortex(q,{text:'Yes, parts can work together.',flags:[]},{text:'Yes, parts can work together through local signals.',flags:[]}).reason,'coherent-assisted');
});
