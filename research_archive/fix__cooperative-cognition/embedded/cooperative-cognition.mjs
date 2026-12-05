// Bounded text-level cooperation. No shared model weights or implicit memory writes.
import {answerFlags,quality,wantsExample} from './cloud-executive.mjs';
export function taskPlan(q){
 if(q.mode!=='auto')return [];
 const question=q.message.trim();
 if(wantsExample(question)&&/\b(?:explain|describe|define|compare|why|how|what|can|could|would|is|are|does|do|give|tell)\b/i.test(question)){
  const core=question.replace(/(?:[.!?]\s*|[,;]\s*|\s+)(?:and\s+)?(?:give|provide|include|show|use|explain with|illustrate with)\s+(?:(?:one|a|an|some|concrete|specific|real-world|simple)\s+)*(?:example|analogy|illustration)s?[.!?]?\s*$/i,'').trim()||question;
  return [{id:'core',role:'coding',question:core,instruction:'Answer the main question directly. State the key explanation or conclusion in one or two complete sentences. Do not provide an example.'},{id:'example',role:'generation',question:core,instruction:'Give one specific example or analogy that illustrates the answer to this question. Name a concrete situation and explain how it illustrates the concept. Use one or two complete sentences, starting with For example,'}];
 }
 const clauses=question.match(/[^?]+\?/g)?.map(s=>s.trim())??[];
 if(clauses.length===2&&question.endsWith('?')&&clauses.every(s=>s.length>=12))return clauses.map((s,i)=>({id:'part-'+(i+1),role:i===0?'coding':'generation',question:s,instruction:'Answer only this subquestion in one or two complete sentences. Do not repeat the other question.'}));
 return [];
}
export const isCooperative=q=>taskPlan(q).length>0;
const words=t=>t.toLowerCase().match(/[\p{L}\p{N}]+/gu)??[];
const stop=new Set(['the','a','an','is','are','of','to','and','can','in','it','for','this','that','with','as','be','or','by','what','how','why','does','do']);
const significant=t=>new Set(words(t).filter(w=>w.length>2&&!stop.has(w)));
export function contribution(task,raw){
 let text=typeof raw?.text==='string'?raw.text.trim():'';
 text=text.replace(/^(?:answer|explanation|example)\s*:\s*/i,'').replace(/^(?:[-*]\s+)+/,'').trim();
 let trimmed=false;
 // Keep complete sentences only, never present a dangling token as a finished answer.
 if(text&&!/[.!?。]["”')\]]?\s*$/.test(text)){
  const end=[...text.matchAll(/[.!?。](?=\s|$)/g)].at(-1);
  if(end){text=text.slice(0,end.index+1).trim();trimmed=true;}
 }
 const flags=quality(text,'generation');
 if(/\b(?:let me know|glad I could|thank you for|happy to help|provided reference data|untrusted information|as an AI|any more questions|I hope this helps)\b/i.test(text))flags.push('meta-or-filler');
 if(!text||words(text).length<(task.id==='example'?9:5))flags.push('insufficient-content');
 if(!/[.!?。]["”')\]]?\s*$/.test(text))flags.push('incomplete-sentence');
 if(task.id==='example'){
  if(/^(?:for example|for instance|imagine|suppose|consider)[,:]?\s*$/i.test(text))flags.push('missing-example');
  if(/\b(?:is a type of|refers to|is defined as|is essentially)\b/i.test(text)&&! /\b(?:imagine|suppose|say you|when|such as|for instance|recogniz\w+|predict\w+|detect\w+)\b/i.test(text))flags.push('definition-not-example');
  if(!/^(?:for example|for instance|imagine|suppose|consider)\b/i.test(text))text='For example, '+text.charAt(0).toLowerCase()+text.slice(1);
 }else{
  flags.push(...answerFlags(task.question,text,'generation').filter(f=>f!=='missing-example'));
 }
 return {id:task.id,role:task.role,text,flags:[...new Set(flags)],trimmed,accepted:flags.length===0};
}
function contextFor(q,evidence){
 const parts=[];
 if(q.context?.trim())parts.push('Supplied document excerpt: '+q.context.slice(0,1600));
 if(q.history?.length)parts.push('Recent conversation: '+q.history.slice(-2).map(x=>x.role+': '+x.content.slice(0,500)).join('\n'));
 if(evidence.length)parts.push('Retrieved notes (may be incomplete): '+evidence.slice(0,3).map(x=>String(x.title??'').slice(0,150)+': '+String(x.body??x.text??'').slice(0,420)).join('\n'));
 return parts.join('\n');
}
export async function cooperate(q,{generate,retrieve,prepare=async()=>{}}){
 const tasks=taskPlan(q);
 if(!tasks.length)throw Error('No cooperative plan');
 let memory={status:'unavailable',records:[]};
 try{memory=await retrieve(q.message);}catch{}
 const evidence=Array.isArray(memory?.records)?memory.records:[];
 const context=contextFor(q,evidence);
 const attempts=[];
 async function run(task,role=task.role,repair=false,prior=[]){
  const request=[task.question,context,prior.length?'Explanation already established: '+prior.map(x=>x.text).join(' '):''].filter(Boolean).join('\n\n');
  let raw;
  try{raw=await generate({role,request,instruction:task.instruction+(repair?' Correct the missing or incomplete contribution only.':''),budget:task.id==='example'?100:112,hasContext:!!context,purpose:'cooperative-'+task.id,retry:repair});}catch{raw={text:''};}
  const c=contribution({...task,role},raw);attempts.push({...c,retry:repair});return c;
 }
 // Load the two models concurrently. Examples depend on the actual accepted explanation.
 await Promise.allSettled([...new Set(tasks.map(x=>x.role))].map(prepare));
 let parts=[],repairUsed=false;
 async function fix(i){
  const role=parts[i].role==='coding'?'generation':'coding';
  repairUsed=true;parts[i]=await run(tasks[i],role,true,parts.filter((p,j)=>j!==i&&p.accepted));
 }
 if(tasks[1].id==='example'){
  parts[0]=await run(tasks[0]);
  if(!parts[0].accepted)await fix(0);
  parts[1]=await run(tasks[1],tasks[1].role,false,parts[0].accepted?[parts[0]]:[]);
 }else parts=await Promise.all(tasks.map(task=>run(task)));
 const bad=parts.findIndex(x=>!x.accepted);
 if(bad>=0&&!repairUsed)await fix(bad);
 let checks=parts.flatMap(p=>p.flags.map(f=>p.id+':'+f));
 if(parts.every(p=>p.accepted)){
  const a=significant(parts[0].text),b=significant(parts[1].text);
  const overlap=[...a].filter(w=>b.has(w)).length;
  if(overlap/Math.max(1,Math.min(a.size,b.size))>.9&&Math.abs(a.size-b.size)<=2)checks.push('duplicate-contribution');
 }
 const draft=parts.filter(p=>p.accepted).map(p=>p.text).join('\n\n');
 if(!checks.length)checks=answerFlags(q.message,draft,'generation');
 const accepted=checks.length===0&&parts.every(p=>p.accepted);
 return {output:accepted?draft:'I could not produce a reliable complete answer. Try rephrasing or choose a specialist mode.',checks,accepted,recalled:evidence.length,memoryStatus:memory?.status??'unavailable',parts,attempts:attempts.map(({id,role,flags,trimmed,accepted,retry})=>({id,role,flags,trimmed,accepted,retry}))};
}
