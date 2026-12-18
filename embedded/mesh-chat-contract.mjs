import assert from 'node:assert/strict';
import {choose,logic,quality,answerFlags,wantsExample,mathIntent} from './cloud-executive.mjs';
import {conversationTopic} from './memory-boundary.mjs';
// Capacity is selected by intent, not by the mere existence of 20 slots.
const boundedLogic=q=>/\b(?:analy[sz]e|solve|reason through|determine)\b/i.test(q.message)&&/\b(?:premises?|constraints?|rules?|distractors?|schedule|overrides?|costs? more|tax(?:ed)?)\b/i.test(q.message);
export function meshTier(q){
 if(q.mode!=='auto')return 0;
 const {role,reason}=choose(q,null);
 const s=q.message.trim().replace(/^(?:please\s+)?(?:analy[sz]e|explain|describe|evaluate)\s+(?=(?:why|how|what|whether|which)\b)/i,'');
 if(reason==='translation-language-pair')return 0;
 if(q.collective&&['generation','reasoning','logic'].includes(role)&&!mathIntent(q))return q.collective.slots;
 if(role==='logic'&&logic(s))return 0;
 if(boundedLogic(q)&&!q.context?.trim())return 20;
 if(!['generation','reasoning','logic'].includes(role))return 0;
 if(role==='reasoning'||role==='logic'||q.context?.trim())return 20;
 if(wantsExample(s)||/\b(?:trade[- ]?offs?|counterarguments?|pros and cons)\b/i.test(s)||(s.match(/\?/g)??[]).length>1)return 20;
 if(/^(?:hi|hello|hey|good (?:morning|evening|afternoon)|thanks|thank you|how are you|how's it going|nice to meet you|goodbye|bye|hola|gracias|buenos d[ií]as)[!.?\s]*$/i.test(s))return 0;
 if(/^(?:what (?:is|are)\b|define\b|what [^?.!]+ (?:is|are)[?.!\s]*$)/i.test(s)&&!/\b(?:difference|relationship|cause|effect|between|versus|why|how)\b/i.test(s))return 0;
 if(/^(?:yes|no|ok(?:ay)?|sure|great|continue|go on|tell me more|really|interesting)[!.?\s]*$/i.test(s)&&!q.history?.length)return 0;
 return 8;
}
export const meshRequest=q=>meshTier(q)>0;
export function meshPolicy(q){
 const tier=meshTier(q);
 if(!tier)return {mode:'direct',tier};
 const question=q.message.trim();
 if(boundedLogic(q)&&!q.context?.trim())return {mode:'analytical',tier};
 if(q.context?.trim()||/^(?:please\s+)?(?:who|when|where|which|how many|what (?:happened|did|does|was|were))\b|\b(?:cite (?:the |your )?(?:sources?|evidence)|according to|verify whether)\b/i.test(question))return {mode:'evidence',tier};
 if(/\b(?:analy[sz]e|compare|trade[- ]?offs?|diagnose|troubleshoot|plan|design|counterexample|example|analogy|why|how (?:does|do|can|would|should)|pros and cons|what if)\b/i.test(conversationTopic(q))||choose(q,null).role==='logic')return {mode:'analytical',tier};
 return {mode:'direct',tier};
}
const groups=[
 ['intent','Identify the exact question and deliverable.','Identify ambiguities and assumptions.','Identify the relevant definition and scope.','Identify constraints and requested level of detail.'],
 ['reason','Work out the causal mechanism or logical relationship.','Derive the answer independently from first principles.','Identify conditions under which the conclusion changes.','Offer a distinct mechanism or explanatory perspective.'],
 ['knowledge','Recall established relevant facts, distinguishing uncertainty.','Identify relevant concepts and relationships.','Check technical or quantitative claims; calculate only when applicable.','Extract relevant support from supplied evidence, distinguishing inference.'],
 ['application','Give a concrete real-world example or demonstration.','Give a different example and explain its relevance.','Translate the abstract mechanism into practical terms.','Give an edge case or counterexample that demonstrates the boundary.'],
 ['critique','Identify plausible misconceptions and correct them.','Challenge unsupported assumptions and factual errors.','Check logical consistency, scope and exceptions.','Identify what cannot be established and what an accurate answer must include.']
];
const roles=['coding','generation','math','generation','math','coding','math','coding','coding','generation','math','reasoning','coding','generation','generation','math','coding','math','coding','generation'];
export const slots=groups.flatMap(([group,...instructions],i)=>instructions.map((instruction,j)=>({id:String(i*4+j).padStart(2,'0'),group,role:roles[i*4+j],instruction})));
export function slotsFor(q){const tier=meshTier(q),selected=tier===20?slots:tier===8?slots.filter(s=>['00','04','05','08','10','12','16','18'].includes(s.id)):[];if(q.collective&&!mathIntent(q))return selected.map((s,i)=>({...s,role:q.collective.roles[i%q.collective.roles.length]}));return selected.map(s=>({...s,role:s.role==='math'&&!mathIntent(q)?(['02','04','10','17'].includes(s.id)?'generation':'coding'):s.role}));}
export const reviewers=[
 {id:'0',role:'coding',focus:'Resolve the main question and identify the strongest reasoning.'},
 {id:'1',role:'math',focus:'Check factual and causal accuracy, contradictions and unsupported claims.'},
 {id:'2',role:'coding',focus:'Check examples, applications, exceptions and concrete evidence.'},
 {id:'3',role:'generation',focus:'Check whether the answer addresses the request completely and clearly.'}
];
export const reviewersFor=q=>reviewers.map(r=>({...r,role:r.role==='math'&&!mathIntent(q)?'generation':r.role}));
export const synthesisRoles=q=>mathIntent(q)?['coding','math']:['coding','generation'];
export const syntheticQuestion='Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.';
export const syntheticGate=t=>/\b(?:yes|emerg\w+|can)\b/i.test(t)&&/\b(?:ant[s]?|bee[s]?|neuron[s]?|flock|swarm|termite[s]?|colony|bird[s]?|school of fish)\b/i.test(t)&&/\b(?:interact\w*|coordinat\w*|communicat\w*|local|collectiv\w*|cooperat\w*)\b/i.test(t)&&!/\b(?:cannot conclude|no explicit information|let me know)\b/i.test(t);
export function completeText(raw){
 let text=String(raw??'').trim().replace(/^(?:answer|response)\s*:\s*/i,'');
 if(!text||/\b(?:let me know|glad I could|happy to help|you've provided|provided reference data|as an AI|any more questions|I agree with you|I see what you mean|your excellent explanation)\b/i.test(text))return '';
 if(!/[.!?。]["”')\]]?$/.test(text)&&!text.endsWith(String.fromCharCode(96))){
  const end=[...text.matchAll(/[.!?。](?=\s|$)/g)].at(-1);if(end)text=text.slice(0,end.index+1);
 }
 return quality(text,'generation').length||!/[.!?。]["”')\]]?$/.test(text)?'':text.slice(0,1800);
}
export function packetCheck(p,{run,commit,id,planHash,phase,slot,role,model}){
 assert.equal(p.schema,'neuralmesh-chat-packet-v1');assert.equal(p.run,run);assert.equal(p.commit,commit);assert.equal(p.request,id);assert.equal(p.planHash,planHash);assert.equal(p.phase,phase);assert.equal(p.slot,slot);assert.equal(p.role,role);assert.equal(p.model,model);assert(typeof p.text==='string'&&p.text.length<=1800);assert(typeof p.accepted==='boolean');assert(Number.isFinite(p.ms)&&p.ms>=0);return p;
}
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
export function selectPeers(rows,vector,limit=8){
 const sorted=rows.filter(r=>r.accepted).map(r=>({...r,score:dot(vector,r.vector)})).sort((a,b)=>b.score-a.score||a.slot.localeCompare(b.slot));
 const selected=[];for(const group of groups.map(x=>x[0])){const p=sorted.find(r=>r.group===group);if(p)selected.push(p);}
 for(const p of sorted)if(selected.length<limit&&!selected.some(x=>x.slot===p.slot))selected.push(p);
 return selected.slice(0,limit);
}
export function finalFlags(q,text){
 const role=choose(q,null).role;
 return [...new Set([...answerFlags(q.message,text,role==='coding'?'coding':'generation'),...(!text||!completeText(text)?['empty-or-incomplete']:[])])];
}

const words=s=>new Set((s.toLowerCase().match(/[\p{L}\p{N}]{3,}/gu)??[]).filter(w=>!['the','and','that','this','with','from','for','example','instance','can','are','was','were','have','has','will','into'].includes(w)));
export function exampleText(raw,core='',question=''){
 let text=completeText(raw);if(!text)return '';
 if(words(text).size<8||/^(?:for example,?\s*)?(?:thank|yes,? i|i think|i agree|i see|that's|you are|you have)/i.test(text))return '';
 if(/^(?:for example,?\s*)?(?:a|an|the)\s+.{0,70}\b(?:is a type of|refers to|is defined as)\b/i.test(text)&&!/\b(?:when|such as|recogniz\w*|detect\w*|predict\w*|classif\w*)\b/i.test(text))return '';
 const a=words(text),b=words(core+' '+question),overlap=[...a].filter(x=>b.has(x)).length;
 if(overlap/Math.max(1,a.size)>.83)return '';
 if(!/^(?:for example|for instance|imagine|suppose|consider|por ejemplo)\b/i.test(text)){
  text=(/\b(?:ejemplo|explica|explique)\b/i.test(question)?'Por ejemplo, ':'For example, ')+text.charAt(0).toLowerCase()+text.slice(1);
 }
 return text;
}
export const exampleRequested=q=>wantsExample(q.message)||/\b(?:ejemplo|ejemplos)\b/i.test(q.message);
export function rankCandidates(rows,queryVector,peers=[]){
 return rows.filter(x=>x.text&&x.vector).map(x=>{
  const similarities=peers.filter(p=>p.accepted&&p.vector).map(p=>dot(x.vector,p.vector)).sort((a,b)=>b-a).slice(0,3);
  const support=similarities.length?similarities.reduce((s,v)=>s+v,0)/similarities.length:0;
  return {...x,score:.6*dot(queryVector,x.vector)+.4*support};
 }).sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id));
}
