import {test} from 'node:test';
import assert from 'node:assert/strict';
import {cortexNotes,chooseCortex,cortexRouting,hasSupportedObservation,completionBudget} from './mesh-chat-cortex.mjs';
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
test('a complete grounded reply for the current document stops before peer inference',()=>{
 const lookup={...q,message:'For the North panel, which finish does the current notice specify? Answer in one complete sentence.'};
 const sources=['The current North panel notice specifies matte green for the North panel. A superseded draft specified blue.'];
 const baseline={text:'The current notice specifies matte green.',flags:[]};
 assert.deepEqual(cortexRouting(lookup,baseline,sources),{assist:false,reason:'verified-source-answer'});
 assert.deepEqual(cortexRouting(lookup,baseline,[]),{assist:false,reason:'no-checkable-evidence'});
 assert.equal(cortexRouting(lookup,baseline,sources,{synthetic:true}).assist,true);
 assert.equal(cortexRouting(lookup,{...baseline,text:'The current notice specifies blue.'},sources).assist,true);
 assert.equal(cortexRouting(lookup,{...baseline,flags:['truncated']},sources).assist,true);
 assert.equal(cortexRouting(lookup,{...baseline,text:baseline.text+' It is weatherproof.'},sources).assist,true);
 assert.equal(cortexRouting({...lookup,message:lookup.message.replace('which finish','which finish and coating')},baseline,sources).assist,true);
 assert.equal(cortexRouting(lookup,baseline,[...sources,'The current North panel notice specifies blue for the North panel.']).assist,true);
 assert.equal(cortexRouting(lookup,baseline,[...sources,'The matte finish is authorized only indoors.']).assist,true);
});
test('synthesis spends a second Cortex call only where the peers can add checkable material',()=>{
 const sources=['The two gauges are calibrated. The red gauge uses a 2 bar limit.'];
 const baseline='The two gauges are calibrated.';
 assert.equal(hasSupportedObservation(q,'[intent 02] The two gauges are calibrated.',baseline,sources),false);
 assert.equal(hasSupportedObservation(q,'[reason 05] The red gauge uses a 9 bar limit.',baseline,sources),false);
 assert.equal(hasSupportedObservation(q,'[knowledge 08] The red gauge uses a 2 bar limit.',baseline,sources),true);
});

test('conversational budget scales to multi-part requests, not private context',()=>{
 assert.equal(completionBudget({message:'What is osmosis?',context:'x'.repeat(4000)}),384);
 assert.equal(completionBudget({message:'What is osmosis? How does it differ from diffusion?'}),768);
 assert.equal(completionBudget({message:'x'.repeat(160)}),768);
});
