// Public diagnostic prompts only. No private memory, no hosted inference.
import assert from 'node:assert/strict';
import {invokeCortex,completionBudget} from './mesh-chat-cortex.mjs';
import {wholeAnswerFlags} from './mesh-chat-synthesis.mjs';
import {conversationPrompt} from './memory-boundary.mjs';
const cases=[
 {id:'reported-failure-reproduction',message:'How did life emerge from nonliving matter on Earth? Explain the leading scientific hypotheses, distinguish established evidence from speculation, and describe what discoveries could help determine which hypothesis is correct. Do not invent sources or present unresolved questions as established facts.'},
 {id:'different-topic-short',message:'What is the difference between evaporation and boiling?'}
];
let failed=0;
for(const c of cases){
 const q={mode:'auto',message:c.message,context:'',history:[]};
 const a=await invokeCortex({question:conversationPrompt(q,[]),notes:'',mode:'independent',answerBudget:completionBudget(q)});
 const flags=wholeAnswerFlags(q,a.text);if(a.finish==='length')flags.push('truncated');
 const result={case:c.id,model:a.model,finish:a.finish,attempts:a.attempts,flags,loadMs:a.loadMs,inferenceMs:a.inferenceMs,output:a.text};
 console.log(JSON.stringify(result));
 if(a.finish!=='stop'||flags.length||!a.text.trim())failed++;
}
assert.equal(failed,0,'Cortex failed to deliver a complete answer; inspect public raw outputs');
