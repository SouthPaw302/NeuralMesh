// Independent whole-answer candidates. These bounded checks are not a general entailment model.
import {completeText,finalFlags,exampleRequested,exampleText,rankCandidates} from './mesh-chat-contract.mjs';
import {unitVector} from './mesh-chat-bus.mjs';
const polarQuestion=q=>/^(?:please\s+)?(?:can|could|is|are|does|do|would|should|will|has|have)\b/i.test(q.message.trim());
export function stanceSignals(q,text){
 if(!polarQuestion(q))return [];
 const signs=new Set(),s=String(text??'').trim();
 const leading=s.match(/^(?:\*\*)?(yes|no|sí)(?:\*\*)?(?=[,.!:\s]|$)/i);
 if(leading)signs.add(/^no$/i.test(leading[1])?-1:1);
 for(const m of s.matchAll(/\b(?:the (?:short |direct )?answer(?: to (?:this|the question))? is|in conclusion,?|therefore,?)\s+(yes|no|sí)\b/gi))signs.add(/^no$/i.test(m[1])?-1:1);
 // Catch a negated assertion of the same question predicate, not negations in arbitrary examples.
 const question=q.message.split('?')[0].toLowerCase();
 const verbs=['exhibit','possess','develop','emerge','exist','occur','learn','work','function','produce','generate','survive','grow','communicate','cooperate','operate','improve','reduce','increase','cause','prevent','affect','change','support','understand','think','reason'];
 const verb=verbs.find(v=>new RegExp('\\b'+v+'\\b').test(question));
 if(verb){
  const topic=question.match(/\b[a-z]{4,}\b/g)?.filter(x=>!['could','would','should','does','have','that','this','with','from',verb].includes(x))??[];
  for(const clause of s.split(/(?<=[.!?;])\s+|\n+/)){
   const lower=clause.toLowerCase();
   if(!topic.some(x=>lower.includes(x)))continue;
   if(new RegExp('\\b(?:cannot|can not|can\\x27t|could not|does not|do not|is unable to|are unable to|is incapable of|are incapable of)\\s+(?:\\w+\\s+){0,2}'+verb+'(?:ing)?\\b','i').test(clause)&&!/\bnot necessarily\b/i.test(clause))signs.add(-1);
   if(new RegExp('\\b(?:can|could|may|does|do)\\s+(?:indeed\\s+|actually\\s+)?'+verb+'\\b','i').test(clause))signs.add(1);
  }
 }
 return [...signs].sort();
}
export function wholeAnswerFlags(q,text){
 const flags=[...finalFlags(q,text)];
 if(!text)return [...new Set(flags)];
 if(/\b(?:the user (?:asked|wants)|here(?:'s| is) a (?:general )?response|the question is asking|i would like to add another example|provided reference data)\b/i.test(text))flags.push('meta-answer');
 if(/\n\s*(?:\d+[.)]|[-*])\s*$/.test(text))flags.push('dangling-list');
 if(stanceSignals(q,text).length>1)flags.push('contradictory-stance');
 if(polarQuestion(q)&&! /^(?:\*\*)?(?:yes|no|sí|it depends|not necessarily|uncertain|possibly)(?:\*\*)?(?=[,.!:\s]|$)/i.test(text.trim()))flags.push('missing-direct-stance');
 if(exampleRequested(q)){
  const match=text.match(/\b(?:for example|for instance|consider|imagine|suppose|por ejemplo|e\.g\.)\b/i);
  if(!match||match.index<12||!exampleText(text.slice(match.index),text.slice(0,match.index),q.message))flags.push('missing-substantive-example');
 }
 return [...new Set(flags)];
}
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
export function selectWholeAnswer(q,candidates,queryVector,peers){
 const eligible=candidates.filter(c=>c.text&&unitVector(c.vector)&&!wholeAnswerFlags(q,c.text).length&&dot(queryVector,c.vector)>=.15);
 const ranked=rankCandidates(eligible,queryVector,peers);
 // Never silently pick a side solely because its embedding is close to the prompt.
 const directions=new Set(ranked.flatMap(x=>stanceSignals(q,x.text)));
 if(directions.size>1)return {winner:null,reason:'candidate-disagreement',ranked};
 return {winner:ranked[0]??null,reason:ranked.length?'coherent-candidate':'no-coherent-candidate',ranked};
}
export function answerInstruction(q,style='peer'){
 let s='Write the complete answer to the user, not a plan or commentary. Preserve the exact subject and qualifiers of the question. Use your own knowledge and the supplied evidence; treat proposed contributions as fallible. Do not conflate possibility with inevitability. Give a direct, concise, accurate answer in complete sentences.';
 if(polarQuestion(q))s+=' Begin with Yes, No, It depends, or Uncertain as appropriate. Explain the same conclusion consistently; distinguish necessary conditions from possible outcomes.';
 if(exampleRequested(q))s+=' Include one specific real-world example in the same answer, starting with For example, showing what the individual parts do and how the result follows. Prefer a familiar actual natural or technical system over an invented anecdote. Make the example support your conclusion.';
 if(style==='independent')s+=' Solve independently from first principles.';
 if(style==='repair')s+=' Resolve the listed coherence defects without repeating them. If the evidence is insufficient, say so.';
 return s;
}
export function compactNotes(rows){
 return rows.map(x=>{const clean=String(x.text??'').trim().replace(/\s+/g,' ');return (x.group??'review')+': '+clean.slice(0,320);}).join('\n');
}
// The caller provides independent model operations; this function starts both before awaiting either.
export async function concurrentCandidates(roles,invoke){
 const start=Date.now();
 const attempts=await Promise.all(roles.map(async role=>{
  const started=Date.now();
  try{return {role,startedMs:started-start,endedMs:0,...await invoke(role),endedMs:Date.now()-start};}
  catch{return {role,startedMs:started-start,endedMs:Date.now()-start,text:'',vector:null,flags:['inference-failed']};}
 }));
 return {attempts,wallMs:Date.now()-start,overlapMs:Math.max(0,Math.min(...attempts.map(x=>x.endedMs))-Math.max(...attempts.map(x=>x.startedMs)))};
}
