import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createState,appendNode} from './typed-computation-state.mjs';
import {runTypedGraph} from './typed-computation-graph.mjs';
import {observe} from './typed-computation-operators.mjs';
import {verifyTypedResult,renderVerified} from './typed-computation-verify.mjs';
import {runCortexGraph,parseSelection} from './typed-computation-cortex.mjs';
const f=field=>({entity:'station',field,revision:'r1'});
const v=value=>({kind:'integer',value,unit:'C'});
const o=(field,value)=>({type:'observation',target:f(field),value:v(value)});
const records=[o('reading',14),o('reference',10),{type:'rule',target:f('residual'),operator:'subtract',operands:[f('reading'),f('reference')]}];
const fixture=(rows=records)=>createState({request:'dev',sources:[{name:'records',revision:'r1',text:rows.map(JSON.stringify).join('\n')}],requested:[f('residual')]});
test('independent replay verifies actual requested result and renders only supported fields',async()=>{
 const w=fixture(),g=await runTypedGraph(w),a=verifyTypedResult(w,g);
 assert(a.complete);assert.equal(a.fields[0].value.value,4);assert.equal(a.fields[0].proof.length,4);
 assert.equal(renderVerified(a),'station.residual [r1]: 4 C');
});
test('reject a validly appended but false derived value and a forged reported value',async()=>{
 const w=fixture(),g=await runTypedGraph(w),n=g.state.payload.nodes.find(x=>x.type==='derived');
 const state=appendNode(g.state,{type:'derived',target:n.target,value:v(999),rule:n.rule,inputs:n.inputs});
 const claim={target:n.target,value:v(999),node:state.payload.nodes.at(-1).id};
 assert.equal(verifyTypedResult(w,{...g,state,requested:[claim]}).fields[0].reason,'incorrect-derivation');
 assert.equal(verifyTypedResult(w,{...g,requested:[{...g.requested[0],value:v(99)}]}).fields[0].reason,'incorrect-reported-value');
});
test('reject hidden conflicting source records and unconfirmed proposals',async()=>{
 const w=fixture([...records,o('reading',15)]),g=await runTypedGraph(w,{observationOperator:s=>observe(s).filter(x=>x.value.value!==15)});
 assert.equal(g.requested[0].value.value,4);
 assert.equal(verifyTypedResult(w,g).fields[0].reason,'conflicting-source-bindings');
 const x=fixture(),bad=await runTypedGraph(x,{mode:'one-shot',observationOperator:s=>observe(s).map(n=>n.target.field==='reading'?{...n,value:v(11)}:n)});
 assert.equal(verifyTypedResult(x,bad).fields[0].reason,'unsupported-observation');
});
test('trusted source snapshot cannot be replaced; unsupported prose is unresolved',async()=>{
 const a=fixture(),b=fixture([o('reading',12),...records.slice(1)]);
 const g=await runTypedGraph(b);assert.equal(verifyTypedResult(a,g).complete,false);
 const prose=createState({request:'prose',sources:[{name:'x',revision:'r1',text:'Station reading 14 C.'}],requested:[f('residual')]});
 assert.equal(verifyTypedResult(prose,await runTypedGraph(prose)).fields[0].reason,'unsupported-source-format');
});
test('selection parser rejects invented indexes, duplicate and partial text',()=>{
 assert.deepEqual(parseSelection('[1,3]',3),[1,3]);
 for(const text of ['[0]','[4]','[1,1]','[1','Here: [1]','{"id":1}'])assert.throws(()=>parseSelection(text,3));
});
test('mock provider checks serialized model interface, bounded repair and verified delivery',async()=>{
 const responses=['[1]','[3]','[2]'];let pending=0,maxPending=0;
 const invoke=async q=>{pending++;maxPending=Math.max(maxPending,pending);assert.equal(q.mode,'independent');await Promise.resolve();pending--;return {text:responses.shift(),finish:'stop',model:'mock-development-only'};};
 const x=await runCortexGraph(fixture(),{invoke});
 assert.equal(maxPending,1);assert(x.result.complete);assert.equal(x.answer,'station.residual [r1]: 4 C');
 assert.deepEqual(x.calls.map(c=>[c.role,c.status]),[['observation','accepted-selection'],['rule','accepted-selection'],['repair','accepted-selection']]);
 assert.equal(x.calls.length,3);
});
test('malformed model responses fail closed without unbounded retries',async()=>{
 const x=await runCortexGraph(fixture(),{invoke:async()=>({text:'invalid',finish:'length'})});
 assert(!x.result.complete);assert(x.answer.includes('Unresolved'));assert(x.calls.length<=3);assert(x.calls.every(c=>c.status==='rejected-selection'));
});

test('source blockers prove actual conflicting spans or missing dependency, not arbitrary candidate failure',async()=>{
 const conflict=fixture([...records,o('reading',15)]);
 const a=verifyTypedResult(conflict,await runTypedGraph(conflict));
 assert.equal(a.fields[0].status,'source-blocked');assert.equal(a.fields[0].reason,'conflicting-source-bindings');
 assert.equal(a.fields[0].blockers[0].target.field,'reading');assert.equal(a.fields[0].blockers[0].evidence.length,2);
 const missing=fixture(records.filter(x=>x.target.field!=='reference'));
 const b=verifyTypedResult(missing,await runTypedGraph(missing));
 assert.equal(b.fields[0].status,'source-blocked');assert.equal(b.fields[0].reason,'missing-source-binding');
 assert.equal(b.fields[0].blockers[0].target.field,'reference');assert.deepEqual(b.fields[0].blockers[0].evidence,[]);
 const complete=fixture();
 const omitted=await runTypedGraph(complete,{mode:'one-shot',observationOperator:s=>observe(s).filter(n=>n.target.field!=='reference')});
 const c=verifyTypedResult(complete,omitted);
 assert.equal(c.fields[0].status,'candidate-failed');assert.deepEqual(c.fields[0].blockers,[]);assert.match(renderVerified(c),/candidate failure/);
});
