import {test} from 'node:test';import assert from 'node:assert/strict';
import {choose,mathIntent} from './cloud-executive.mjs';
import {slotsFor,reviewersFor,synthesisRoles} from './mesh-chat-contract.mjs';
export const cases=[
 ['Evaluate the architecture of our brain.','generation'],
 ['Solve our problem with runner synchronization.','generation'],
 ['How many runners can GitHub use in 2026?','generation'],
 ['What is a mathematical model?','generation'],
 ['Explain why math models hallucinate numbers.','generation'],
 ['Describe the Qwen2.5 Math 1.5B model.','generation'],
 ['Compare 20 runners and 8 runners as an architecture.','generation'],
 ['Calculate the risks of relying on one model.','generation'],
 ['How does the brain learn?','generation'],
 ['What is the history of algebra?','generation'],
 ['What is 9 times 7?','arithmetic'],
 ['Calculate 15% of 240','arithmetic'],
 ['Solve x^2 - 5x + 6 = 0','math'],
 ['Find the derivative of sin(x) with respect to x.','math'],
 ['Evaluate the integral of x squared.','math'],
 ['Calculate the probability of at least two heads in three coin flips.','math'],
 ['What is the average of 12, 15, and 21?','math'],
 ['How much does 8 items at 12 dollars each cost?','math'],
 ['Estimate the compound interest on $1000 at 5% for 3 years.','math'],
 ['Resuelve la ecuación x^2 = 16.','math'],
 ['Translate to English: calcula 5 por 6','translation'],
 ['Write a Python function to solve a quadratic equation.','coding'],
 ['Classify the sentiment of this review: 5 stars!','sentiment'],
 ['Extract the named entities in this text: Alice has 10 apples.','entities'],
 ['Generate an embedding vector for 123 words.','embedding'],
 ['Second Brain: graph','knowledge'],
 ['What do you remember about my math homework?','memory-read']
];
export const q=message=>({mode:'auto',message,context:'',history:[]});
test('mixed conversation and specialist routing with hostile learned labels',()=>{
 for(const [message,expected] of cases){
  for(const learned of [null,'math','vision','coding','generation']){
   assert.equal(choose(q(message),learned).role,expected,message+' learned='+learned);
  }
  if(!['arithmetic','math'].includes(expected)){
   assert(!mathIntent(q(message)),message);
   assert(![...slotsFor(q(message)),...reviewersFor(q(message))].some(s=>s.role==='math'),message);
   assert(!synthesisRoles(q(message)).includes('math'),message);
  }
 }
 assert.equal(choose({...q('Evaluate this equation'),mode:'math'},'vision').role,'math');
 assert.equal(choose({...q('What is the total of these values?'),context:'12, 15 and 21'},'vision').role,'reasoning');
});
