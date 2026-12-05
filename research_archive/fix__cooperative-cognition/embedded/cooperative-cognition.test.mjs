import {test} from 'node:test';
import assert from 'node:assert/strict';
import {taskPlan,cooperate,contribution} from './cooperative-cognition.mjs';
import {choose,needsBrain,needsLearnedRoute} from './cloud-executive.mjs';
const q=message=>({mode:'auto',message,context:'',history:[]});
const input=q('Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.');
test('plan disjoint contributions instead of duplicate full answers',()=>{
 const p=taskPlan(input);assert.deepEqual(p.map(x=>[x.id,x.role]),[['core','coding'],['example','generation']]);
 assert.notEqual(p[0].instruction,p[1].instruction);
 assert.equal(choose(input,'coding').role,'generation');assert.equal(needsBrain(input),true);
 assert.equal(needsLearnedRoute(q('A network of cells: give an example.')),false);
 assert.equal(taskPlan(q('Define an ecosystem.')).length,0);
 assert.equal(taskPlan({...input,mode:'coding'}).length,0);
 assert.equal(taskPlan(q('What is a map? How does a compass work?')).length,2);
});
test('retrieval precedes model calls and accepted contributions are composed',async()=>{
 const seen=[];const out=await cooperate(input,{retrieve:async()=>{seen.push('memory');return {status:'matched',records:[{title:'Swarm',body:'Ant colonies coordinate via pheromones.'}]};},generate:async x=>{seen.push(x.purpose);assert.equal(seen[0],'memory');assert.match(x.request,/pheromones/);if(x.purpose.endsWith('example'))assert.match(x.request,/local interactions/i);return {text:x.purpose.endsWith('core')?'Yes. Local interactions between simple agents can create complex collective behavior.':'For example, ants follow scent trails and collectively find efficient paths to food.'};}});
 assert.equal(out.accepted,true);assert.equal(out.recalled,1);assert.equal(out.attempts.length,2);assert.match(out.output,/ants/);
});
test('repair only missing subtask, reject if repair also fails',async()=>{
 const calls=[];const run=good=>cooperate(input,{retrieve:async()=>{throw Error();},generate:async x=>{calls.push(x);return {text:x.purpose.endsWith('core')?'Yes. Simple agents can collectively exhibit intelligence through local interactions.':x.retry&&good?'For example, ants collectively find food by following and reinforcing scent trails.':'For example,'};}});
 const fixed=await run(true);assert.equal(fixed.accepted,true);assert.equal(calls.length,3);assert.equal(calls[2].purpose,'cooperative-example');assert.match(calls[2].request,/local interactions/);
 const failed=await run(false);assert.equal(failed.accepted,false);assert.match(failed.output,/could not produce/);
});
test('discard incomplete tail without fabricating punctuation',()=>{
 const task=taskPlan(input)[0];const c=contribution(task,{text:'Yes, simple agents can coordinate to produce intelligent behavior. Another thing is that'});
 assert.equal(c.accepted,true);assert.equal(c.trimmed,true);assert.doesNotMatch(c.text,/Another/);
 assert.equal(contribution(task,{text:'Simple agents could possibly'}).accepted,false);
 assert.equal(contribution(taskPlan(input)[1],{text:'For example, I am glad I could provide useful insights. Let me know if you have more questions.'}).accepted,false);
});
