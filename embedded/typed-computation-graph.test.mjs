import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createState,verifyState} from './typed-computation-state.mjs';
import {runTypedGraph} from './typed-computation-graph.mjs';
import {observe,interpret,compute} from './typed-computation-operators.mjs';
const f=(field,revision='r1')=>({entity:'equipment',field,revision});
const i=(value,unit='C')=>({kind:'integer',value,unit});
const d=(value,unit='C')=>({kind:'decimal',value,unit});
const b=value=>({kind:'boolean',value,unit:null});
const t=value=>({kind:'time',value,unit:'minute-of-day'});
const o=(field,value,revision='r1')=>({type:'observation',target:f(field,revision),value});
const r=(field,operator,operands)=>({type:'rule',target:f(field),operator,operands:operands.map(x=>f(x))});
const records=[o('reading',i(14)),o('reference',i(10)),o('tolerance',i(2)),o('unrelated-a',i(3)),o('unrelated-b',i(4)),r('residual','subtract',['reading','reference']),r('within','lte',['residual','tolerance']),r('unrelated','add',['unrelated-a','unrelated-b'])];
const fixture=(rows=records,requested=['residual','within','unrelated'])=>createState({request:'development',sources:[{name:'records',revision:'r1',text:rows.map(JSON.stringify).join('\n')}],requested:requested.map(x=>f(x))});
const results=x=>Object.fromEntries(x.requested.map(y=>[y.target.field,y.value?.value??null]));
test('separate observation and rule operators feed complementary exact calculations',async()=>{
 const w=fixture();
 assert.equal(observe(w).length,5);assert.equal(interpret(w).length,3);
 const x=await runTypedGraph(w);
 assert.deepEqual(results(x),{residual:4,within:false,unrelated:7});
 assert.equal(x.stop,'candidate-complete');assert.equal(x.verified,false);
 assert.deepEqual(x.invocations,{observation:1,rule:1,repair:0});
 assert.deepEqual(verifyState(x.state),x.state.payload);
});
test('targeted feedback changes dependent computation, preserving unrelated work',async()=>{
 // Explicit development fault injection, not a measured model failure.
 const fault=w=>observe(w).map(x=>x.target.field==='reading'?{...x,value:i(11)}:x);
 const one=await runTypedGraph(fixture(),{mode:'one-shot',observationOperator:fault});
 const graph=await runTypedGraph(fixture(),{observationOperator:fault});
 assert.deepEqual(results(one),{residual:1,within:true,unrelated:7});
 assert.deepEqual(results(graph),{residual:4,within:false,unrelated:7});
 assert.equal(one.stop,'unresolved');assert.equal(graph.stop,'candidate-complete');
 assert.equal(graph.invocations.repair,1);assert.equal(graph.trace.length,2);
 const prior=new Map(one.requested.map(x=>[x.target.field,x.node]));
 assert(graph.trace[1].invalidated.includes(prior.get('residual')));
 assert(graph.trace[1].invalidated.includes(prior.get('within')));
 assert(!graph.trace[1].invalidated.includes(prior.get('unrelated')));
 assert.equal(graph.requested.find(x=>x.target.field==='unrelated').node,prior.get('unrelated'));
 assert(graph.trace[1].computed.some(x=>x.id===prior.get('unrelated')&&x.reused));
 assert(graph.state.payload.nodes.some(x=>x.id===prior.get('residual')));
 assert.equal(graph.verified,false);
});
test('repair a missing observation without rerunning unrelated extraction',async()=>{
 const x=await runTypedGraph(fixture(),{observationOperator:w=>observe(w).filter(n=>n.target.field!=='reference')});
 assert.equal(results(x).residual,4);assert.equal(x.trace[0].issues.some(y=>y.reason==='missing-binding'),true);assert.equal(x.invocations.repair,1);
});
test('conflicting matched observations are not resolved by voting or insertion order',async()=>{
 const x=await runTypedGraph(fixture([...records,o('reading',i(15))]));
 assert.equal(results(x).residual,null);assert.equal(results(x).within,null);assert.equal(results(x).unrelated,7);
 assert(x.issues.some(y=>y.reason==='ambiguous-binding'));assert.equal(x.stop,'no-new-state');
});
test('missing record, stale revision and cyclic rule terminate without inventing values',async()=>{
 const missing=await runTypedGraph(fixture(records.filter(x=>x.target.field!=='reading').concat(o('reading',i(14),'r2'))));
 assert.equal(results(missing).residual,null);
 const cycle=await runTypedGraph(fixture([r('a','add',['b','b']),r('b','add',['a','a'])],['a']));
 assert.equal(results(cycle).a,null);assert(cycle.issues.some(y=>y.reason==='cycle'));assert(cycle.trace.length<=2);
});
test('exact unit, decimal, time and boolean operations; incompatible operands fail closed',()=>{
 assert.deepEqual(compute('subtract',[d('14.25'),d('10.10')]),d('4.15'));
 assert.deepEqual(compute('add',[t(850),i(80,'minute')]),t(930));
 assert.deepEqual(compute('subtract',[t(930),t(850)]),i(80,'minute'));
 assert.deepEqual(compute('multiply',[i(3,'1'),d('2.5')]),d('7.5'));
 assert.deepEqual(compute('equal',[i(2),d('2.0')]),b(true));
 assert.deepEqual(compute('all',[b(true),b(false)]),b(false));
 assert.throws(()=>compute('add',[i(1,'C'),i(2,'F')]));
 assert.throws(()=>compute('add',[t(1439),i(2,'minute')]));
 assert.throws(()=>compute('multiply',[d('0.000001','1'),d('0.000001')]));
 assert.throws(()=>compute('lte',[b(false),b(true)]));
 assert.throws(()=>compute('eval',[i(1),i(2)]));
});
test('operator role and repair frontier enforced; no trusted derived outputs accepted',async()=>{
 await assert.rejects(runTypedGraph(fixture(),{observationOperator:interpret}));
 await assert.rejects(runTypedGraph(fixture(),{observationOperator:w=>observe(w).filter(n=>n.target.field!=='reference'),repairOperator:w=>observe(w)}));
 await assert.rejects(runTypedGraph(fixture(),{ruleOperator:()=>[{type:'derived'}]}));
});
test('no progress ends after one repair; operator failures do not fabricate an answer',async()=>{
 const x=await runTypedGraph(fixture(),{observationOperator:()=>[],repairOperator:()=>[]});
 assert.equal(x.stop,'no-new-state');assert.equal(x.trace.length,1);assert.equal(x.invocations.repair,1);
 await assert.rejects(runTypedGraph(fixture(),{observationOperator:()=>{throw Error('operator unavailable');}}));
});
