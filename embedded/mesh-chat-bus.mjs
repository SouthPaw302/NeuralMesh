// Contribution vectors are transported once with the already authenticated packet.
// Similarity is a prioritization signal, not a truth or entailment classifier.
import assert from 'node:assert/strict';
import {meshTier,reviewersFor,exampleRequested} from './mesh-chat-contract.mjs';
const dot=(a,b)=>a.reduce((sum,x,i)=>sum+x*b[i],0);
export const unitVector=v=>Array.isArray(v)&&v.length===384&&v.every(Number.isFinite)&&Math.abs(dot(v,v)-1)<.001;
export function checkSemanticPacket(p,encoder){
 assert.equal(p.encoder,encoder);
 assert.equal(typeof p.accepted,'boolean');
 if(p.accepted){assert(p.text.trim());assert(unitVector(p.vector),'missing or invalid contribution vector');}
 else {assert.equal(p.text,'');assert.equal(p.vector,null);}
 return p;
}
export function initialReviewers(q){
 const ids=meshTier(q)===20?['0','2','3']:['0','3'];
 return reviewersFor(q).filter(r=>ids.includes(r.id));
}
export function workerCoverage(rows,planned=rows.length){
 const good=rows.filter(x=>x.accepted);
 const groups=new Set(good.map(x=>x.group)).size;
 return {accepted:good.length,groups,adequate:planned>0&&good.length>=Math.ceil(planned*.6)&&groups===5};
}
// Narrow polarity signal for direct yes/no questions. Unknown is not agreement.
export function explicitPolarity(question,text){
 if(!/^(?:please\s+)?(?:can|could|is|are|does|do|would|should|will|has|have)\b/i.test(question.trim()))return 0;
 if(/^\s*(?:yes|sí)\b[,.!:\s]/i.test(text))return 1;
 if(/^\s*no\b[,.!:\s]/i.test(text))return -1;
 return 0;
}
export function quorumDecision(q,rows,reviews,queryVector,planned=rows.length,{analytical=false}={}){
 const coverage=workerCoverage(rows,planned),remaining=reviewersFor(q).filter(r=>!reviews.some(x=>x.slot===r.id));
 const accepted=reviews.filter(x=>x.accepted&&(!analytical||dot(queryVector,x.vector)>=.15));
 const core=accepted.filter(x=>!(exampleRequested(q)&&x.slot==='2'));
 const reasons=[];
 let agreement=null,minRelevance=null;
 if(!coverage.adequate)reasons.push('insufficient-worker-coverage');
 if(accepted.length<2||core.length<2)reasons.push('insufficient-review-quorum');
 if(core.length>=2){
  const pairs=[];for(let i=0;i<core.length;i++)for(let j=i+1;j<core.length;j++)pairs.push(dot(core[i].vector,core[j].vector));
  agreement=Math.min(...pairs);minRelevance=Math.min(...core.map(x=>dot(queryVector,x.vector)));
  if(agreement<.25)reasons.push('low-review-agreement');
  if(minRelevance<.15)reasons.push('low-topic-relevance');
  const polarities=core.map(x=>explicitPolarity(q.message,x.text));
  if(polarities.includes(1)&&polarities.includes(-1))reasons.push('opposite-explicit-polarity');
 }
 if(accepted.length>=2&&new Set(accepted.map(x=>x.role)).size<2)reasons.push('low-model-diversity');
 const next=coverage.adequate&&reasons.length?remaining.find(r=>!accepted.some(x=>x.role===r.role))??remaining[0]??null:null;
 return {coverage,accepted:accepted.length,core:core.length,agreement,minRelevance,reasons,next:next?.id??null,exhausted:reasons.length>0&&!next};
}
