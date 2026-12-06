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
 // Normalize common lead-ins for validation while preserving the original answer for display.
 const normalized=String(text??'')
  .replace(/^[ \t]*(?:#{1,6}[ \t]+)?(?:\*\*)?(?:example|ejemplo)[ \t]*:[ \t]*(?:\*\*)?/gim,'For example, ')
  .replace(/\b(?:a|an|one|the)\s+(?:(?:classic|common|concrete|clear|familiar|practical|real(?:-world)?|simple|illustrative)\s+){0,2}example\s+(?:is|would be|comes from)\s+/gi,'For example, ');
 const flags=[...finalFlags(q,normalized)];
 if(!text)return [...new Set(flags)];
 if(/\b(?:the user (?:asked|wants)|here(?:'s| is) a (?:general )?response|the question is asking|i would like to add another example|provided reference data)\b/i.test(text))flags.push('meta-answer');
 if(/\n\s*(?:\d+[.)]|[-*])\s*$/.test(text))flags.push('dangling-list');
 if(stanceSignals(q,text).length>1)flags.push('contradictory-stance');
 if(polarQuestion(q)&&! /^(?:\*\*)?(?:yes|no|sí|it depends|not necessarily|uncertain|possibly)(?:\*\*)?(?=[,.!:\s]|$)/i.test(text.trim()))flags.push('missing-direct-stance');
 if(exampleRequested(q)){
  const match=normalized.match(/\b(?:for example|for instance|consider|imagine|suppose|por ejemplo|e\.g\.)\b/i);
  if(!match||match.index<12||!exampleText(normalized.slice(match.index),normalized.slice(0,match.index),q.message))flags.push('missing-substantive-example');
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
 let s='Answer the exact question in plain English. Preserve all qualifiers. Use 2–4 complete sentences, no list, no headings, no invented research or citations. Notes may be wrong.';
 if(polarQuestion(q))s+=' Begin with Yes, No, It depends, or Uncertain. Explain why.';
 if(exampleRequested(q))s+=' Then start a sentence with For example, and name a real case. Explain how it illustrates the same conclusion.';
 if(style==='independent')s+=' Reason independently.';
 if(style==='repair')s+=' Correct the identified omissions; do not change the question.';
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

// Demonstrations teach answer form, never the benchmark's subject or expected facts.
export function answerDemos(q){
 if(!exampleRequested(q))return [];
 return polarQuestion(q)?[
  {role:'user',content:'Can a metal spoon become warm without touching a flame? Explain with an example.'},
  {role:'assistant',content:'Yes, heat can move through a metal spoon by conduction. For example, a spoon left in a cup of hot tea gradually warms because energy transfers from the tea into the metal.'},
  {role:'user',content:'Can a shadow exist in complete darkness? Explain with an example.'},
  {role:'assistant',content:'No, a shadow requires light to be blocked by an object. For example, a person standing between a lamp and a wall casts a shadow, but turning off the lamp in a completely dark room removes the visible shadow.'}
 ]:[
  {role:'user',content:'Explain thermal insulation with an example.'},
  {role:'assistant',content:'Thermal insulation slows the transfer of heat between places at different temperatures. For example, a thick wool blanket traps air and reduces the rate at which body heat escapes into colder surroundings.'}
 ];
}
const filler=/\b(?:the question is asking|the user asked|can you provide an example|consider the following scenario|hypothetical scenario|i would like to|another example could be)\b/i;
export function focusedNotes(q,rows,reviews,queryVector){
 const relevance=v=>unitVector(v)?dot(queryVector,v):-1;
 const examples=rows.filter(x=>x.accepted&&x.group==='application'&&!filler.test(x.text)&&!/\?\s*$/.test(x.text));
 const application=[...examples,...reviews.filter(x=>x.accepted&&x.slot==='2'&&!filler.test(x.text))].sort((a,b)=>relevance(b.vector)-relevance(a.vector)).slice(0,3);
 const core=rows.filter(x=>x.accepted&&['reason','knowledge'].includes(x.group)&&!filler.test(x.text)&&stanceSignals(q,x.text).length<=1).sort((a,b)=>relevance(b.vector)-relevance(a.vector)).slice(0,2);
 return {core:compactNotes(core),examples:compactNotes(application),selected:[...core,...application].map(x=>x.slot)};
}
