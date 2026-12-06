import {test} from 'node:test';
import assert from 'node:assert/strict';
import {stanceSignals,wholeAnswerFlags,selectWholeAnswer,answerInstruction,concurrentCandidates,compactNotes,answerDemos,focusedNotes} from './mesh-chat-synthesis.mjs';
const q=message=>({mode:'auto',message,context:'',history:[]});
const v=Array.from({length:384},(_,i)=>i===0?1:0);
const c=(id,text)=>({id,text,vector:v});
test('detect explicit and predicate-level contradiction without treating qualified possibility as a denial',()=>{
 const req=q('Can a system of individually unintelligent components exhibit intelligence collectively? Explain with an example.');
 assert.deepEqual(stanceSignals(req,'Yes, components can exhibit intelligence collectively. The system cannot exhibit intelligence collectively.'),[-1,1]);
 assert.deepEqual(stanceSignals(req,'Yes, such components can exhibit intelligence collectively. This does not necessarily happen in every system.'),[1]);
 assert(wholeAnswerFlags(req,'Yes, components can exhibit intelligence collectively. The answer is no. For example, ants use scent trails to coordinate food collection.').includes('contradictory-stance'));
 assert(!wholeAnswerFlags(req,'Yes, simple components can exhibit intelligence collectively through local interactions. For example, ants follow and reinforce scent trails, allowing a colony to find a short route to food.').length);
});
test('reject absent examples, meta commentary, indirect yes/no answers and conflicting candidates',()=>{
 const req=q('Can simple components work collectively? Explain with an example.');
 assert(wholeAnswerFlags(req,'Yes, components can work collectively.').includes('missing-substantive-example'));
 assert(wholeAnswerFlags(req,'The user asked for a general response.').includes('meta-answer'));
 assert(wholeAnswerFlags(req,'Components work collectively. For example, ants follow scent trails to coordinate food collection.').includes('missing-direct-stance'));
 const a=c('a','Yes, simple components can work collectively. For example, ants follow and reinforce scent trails until the colony discovers a shorter route to a food source.');
 const b=c('b','No, isolated components cannot work collectively. For example, independent machines without communication cannot share tasks effectively.');
 assert.equal(selectWholeAnswer(req,[a,b],v,[]).reason,'candidate-disagreement');
 assert.equal(selectWholeAnswer(req,[a],v,[]).winner.id,'a');
});
test('whole-answer instruction adapts to question and example requirements',()=>{
 assert.match(answerInstruction(q('Can components work together? Explain with an example.')),/Begin with Yes/);
 assert.match(answerInstruction(q('Explain ocean tides with an example.')),/name a real case/);
 assert.doesNotMatch(answerInstruction(q('Explain ocean tides.')),/Begin with Yes/);
 assert.match(compactNotes([{group:'reason',text:'some evidence'}]),/reason: some evidence/);
});
test('candidate calls really start independently and one failure does not cancel the other',async()=>{
 let active=0,peak=0;
 const result=await concurrentCandidates(['coding','generation'],async role=>{
  active++;peak=Math.max(peak,active);await new Promise(r=>setTimeout(r,20));active--;
  if(role==='coding')throw Error('fixture failure');
  return {text:'A complete answer.',vector:v,flags:[]};
 });
 assert.equal(peak,2);assert(result.overlapMs>0);assert.equal(result.attempts.length,2);
 assert.deepEqual(result.attempts[0].flags,['inference-failed']);
 assert.equal(result.attempts[1].text,'A complete answer.');
});

test('format examples are unrelated to the target and focus notes on useful application and core workers',()=>{
 const req=q('Can birds communicate? Explain with an example.');
 const demos=answerDemos(req);assert.equal(demos.length,4);assert(demos.every(x=>!x.content.includes('birds')));
 const rows=[{slot:'00',group:'intent',accepted:true,text:'The question is asking about birds.',vector:v},{slot:'04',group:'reason',accepted:true,text:'Bird calls can communicate warnings.',vector:v},{slot:'12',group:'application',accepted:true,text:'A bird alarm call alerts nearby birds to a predator.',vector:v},{slot:'13',group:'application',accepted:true,text:'Can you provide an example?',vector:v}];
 const focus=focusedNotes(req,rows,[],v);assert.deepEqual(focus.selected,['04','12']);assert.match(focus.examples,/alarm call/);assert(!focus.core.includes('question is asking'));
});

test('example heading is accepted only when it has substantive example content',()=>{
 const req=q('Can simple components work collectively? Explain with an example.');
 const valid='Yes, simple components can work collectively through local interactions.\n\n**Example:**\nAnts follow and reinforce scent trails until the colony discovers a shorter route to a food source.';
 assert.deepEqual(wholeAnswerFlags(req,valid),[]);
 assert(wholeAnswerFlags(req,'Yes, components can work collectively.\n\n**Example:**').includes('missing-substantive-example'));
});

test('a complete flocking example is accepted with a natural example lead-in',()=>{
 const req=q('Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.');
 const gained='Yes, interactions between simple parts can produce coordinated behavior. A classic example is a flock of birds: each bird follows local spacing and alignment rules, and those interactions let the flock move together around obstacles.';
 assert.deepEqual(wholeAnswerFlags(req,gained),[]);
 assert.deepEqual(wholeAnswerFlags(req,gained.replace('classic example is','concrete example often cited in such discussions is')),[]);
 const empty='Yes, interactions between simple parts can produce coordinated behavior. A classic example is a system of components exhibiting intelligence collectively.';
 assert(wholeAnswerFlags(req,empty).includes('missing-substantive-example'));
});
