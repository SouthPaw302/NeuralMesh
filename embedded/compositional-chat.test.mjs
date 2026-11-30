import {test} from 'node:test';import assert from 'node:assert/strict';
import {decompose,compose,completeSentences,projectEvidenceRequested} from './compositional-chat.mjs';
import {choose,needsBrain,needsModels} from './cloud-executive.mjs';
const prompt='Explain how a greenhouse cooling system works, give an example, and identify limitations.';
const context='A greenhouse controller combines readings from temperature sensors. When the mean temperature exceeds 30 degrees Celsius, the controller opens vents and starts a fan. For example, readings of 31, 32 and 33 degrees have a mean of 32, so the fan starts. The system cannot cool below the outside air temperature using ventilation alone.';
test('multi-part routing avoids unrelated private brain and model loads for supplied references',()=>{
 const q={mode:'auto',context:'',message:prompt};
 assert.deepEqual(decompose(prompt).map(x=>x.id),['mechanism','example','limitations']);
 assert.equal(choose(q,'coding').reason,'compositional-intent');assert(!needsBrain(q));
 assert.equal(decompose('Explain gravity with an example.'),null);
 assert.equal(choose({...q,message:'Write a Python function that describes benefits and limitations.'},'generation').role,'coding');
 assert(!needsBrain({...q,context}));assert(!needsModels({...q,context}));
 assert(projectEvidenceRequested('Explain NeuralMesh and give an example.'));assert(!projectEvidenceRequested(prompt));
});
test('grounded answer preserves causal condition, example and constraint without a model',async()=>{
 const a=await compose({question:prompt,facets:decompose(prompt),context,flags:()=>[],generate:async()=>{assert.fail('model must not be called')}});
 assert.equal(a.sections.length,3);assert.equal(a.sources,1);assert(a.sections.every(x=>!x.generated&&x.evidence&&x.extractive));
 assert.match(a.output,/mean temperature exceeds 30 degrees Celsius/);assert.match(a.output,/opens vents and starts a fan/);
 assert.match(a.output,/31, 32 and 33 degrees/);assert.match(a.output,/cannot cool below the outside air temperature/);
 assert(!/heat pump|refrigerant/.test(a.output));
});
test('unrelated corpus is not evidence; one model call for ungrounded composition',async()=>{
 let calls=0;
 const a=await compose({question:prompt,facets:decompose(prompt),records:[{id:'unrelated',title:'Runner tests',body:'The system cannot exceed its budget.'}],flags:()=>[],generate:async f=>{calls++;assert.equal(f.id,'all');return 'Mechanism: Sensors control fans and vents.\nExample: A hot greenhouse activates its fan.\nLimitations: Ventilation is limited by outside temperature.';}});
 assert.equal(calls,1);assert.equal(a.sources,0);assert.equal(a.sections.length,3);assert(!a.output.includes('Runner tests'));
 assert.equal(completeSentences('An unfinished phrase'),'');
});
test('unsupported facets remain missing rather than inventing source evidence',async()=>{
 const a=await compose({question:prompt,facets:decompose(prompt),generate:async()=>'',flags:()=>[]});
 assert.equal(a.failures.length,3);assert.equal(a.sources,0);assert.match(a.output,/could not establish/);
});
