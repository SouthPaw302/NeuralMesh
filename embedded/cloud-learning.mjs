import fs from 'node:fs/promises';
import {classify,verify,update} from './continuous-learning.mjs';
import {unwrap} from './experiential-memory.mjs';
import {encode} from './cognitive-router.mjs';
// Independent conversation-oriented checks, deliberately not the replay prompts.
export const heldout=[['Give me a brief overview of photosynthesis.','generation'],['Explain why leaves change colour.','generation'],['What causes ocean tides?','generation'],['Translate into English: La montaña está lejos.','translation'],['Calculate 42 divided by 6.','math'],['Implement a Python function to reverse a list.','coding'],['Extract the names of people from the paragraph.','entities'],['Generate an embedding vector for this sentence.','embedding'],['Classify the sentiment of this review.','sentiment'],['Answer using the supplied reference passage.','reasoning'],['Identify the main object in this photograph.','vision'],['Transcribe the spoken audio clip.','audio']];
export async function candidateFor(base,feedback,pipe){if(!feedback?.length)return {checkpoint:base,stats:{candidates:0,promoted:false,reason:'no-feedback'}};verify(base);let next=base;const guard=new Set(heldout.map(x=>x[0].trim().toLowerCase()));const metrics=JSON.parse(await fs.readFile('evidence/stage16/metrics.json','utf8'));const targets=new Map(metrics.details.map(x=>[x.id,x.target]));const protectedRows=[];for(const name of (await fs.readdir('evidence/stage16/receipts')).filter(n=>n.endsWith('.json')).sort()){const receipt=unwrap(JSON.parse(await fs.readFile('evidence/stage16/receipts/'+name,'utf8')));for(const x of receipt.results){guard.add(x.text.trim().toLowerCase());protectedRows.push({vector:x.vector,role:targets.get(x.id)});}}const vectors=[];for(const [text,role] of heldout)vectors.push({vector:await encode(pipe,text),role});let applied=0;for(const x of feedback){if(guard.has(x.text.trim().toLowerCase()))continue;next=update(next,{id:'chat-'+x.id,role:x.role,text:x.text,generation:3,vector:await encode(pipe,x.text)});applied++;}verify(next);const fresh=compare(base,next,vectors),retention=compare(base,next,protectedRows);const promoted=applied>0&&fresh.after>fresh.before&&fresh.regressions===0&&retention.regressions===0&&protectedRows.length===50;return {checkpoint:promoted?next:base,stats:{candidates:applied,promoted,heldoutBefore:fresh.before,heldoutAfter:fresh.after,heldoutCount:vectors.length,heldoutRegressions:fresh.regressions,retentionBefore:retention.before,retentionAfter:retention.after,retentionCount:protectedRows.length,retentionRegressions:retention.regressions,reason:promoted?'strict-improvement':'candidate-not-promoted'}};}

function compare(base,candidate,rows){
 const scores={before:0,after:0,regressions:0};
 for(const {vector,role} of rows){
  const before=classify(base,vector)===role,after=classify(candidate,vector)===role;
  scores.before+=Number(before);scores.after+=Number(after);
  scores.regressions+=Number(before&&!after);
 }
 return scores;
}
