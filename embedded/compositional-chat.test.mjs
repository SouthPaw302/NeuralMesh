import {test} from 'node:test';import assert from 'node:assert/strict';
import {decompose,compose,completeSentences,selectPassage,evidenceQuery} from './compositional-chat.mjs';
import {choose,needsBrain} from './cloud-executive.mjs';
const prompt='Imagine an orchard with simple sensors. Explain the mechanism, provide an example, and identify limitations.';
test('detect multi-part intent without overriding basic questions or specialists',()=>{
 const q={mode:'auto',context:'',message:prompt};
 assert.deepEqual(decompose(prompt).map(x=>x.id),['mechanism','example','limitations']);
 assert.equal(choose(q,'coding').reason,'compositional-intent');assert(needsBrain(q));
 assert.equal(decompose('Explain gravity with an example.'),null);
 assert.equal(choose({...q,message:'Write a Python function that describes benefits and limitations.'},'generation').role,'coding');
 assert.equal(needsBrain({...q,context:'Reference'}),false);
});
test('assemble different outputs and retain completed sentences, exact source spans',async()=>{
 const rec={id:'a',title:'Source',body:'Sensors cooperate through a central controller to combine readings. An example is an orchard system with ten sensors. The system cannot detect faults in every sensor.',locator:'https://example.invalid/source',confidence:'documented'};
 const calls=[];
 const a=await compose({question:prompt,facets:decompose(prompt),records:[rec],flags:()=>[],generate:async(f,q,e)=>{calls.push(f.id);return 'The '+f.id+' is described in the reference. Unfinished fragment';},extract:async(f,q,e)=>({answer:e.slice(0,10),score:.8})});
 assert.deepEqual(calls,['mechanism','example','limitations']);assert.equal(a.sections.length,3);assert.equal(a.sources,1);assert(a.sections.every(x=>x.generated&&x.evidence&&x.extractive));assert(!a.output.includes('Unfinished fragment'));
 assert(a.output.includes('https://example.invalid/source'));assert.equal(completeSentences('An unfinished phrase'),'');
});
test('unsupported facets honestly reported, not filled with invented evidence',async()=>{
 const a=await compose({question:prompt,facets:decompose(prompt),generate:async()=>'',flags:()=>[]});
 assert.equal(a.failures.length,3);assert.equal(a.sources,0);assert.match(a.output,/could not establish/);
});
