import assert from 'node:assert/strict';
import {choose,logic,quality,answerFlags} from './cloud-executive.mjs';
export function meshRequest(q){
 const role=choose(q,null).role;
 return q.mode==='auto'&&(['generation','reasoning','coding','math'].includes(role)||(role==='logic'&&!logic(q.message)));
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
export const reviewers=[
 {id:'0',role:'coding',focus:'Resolve the main question and identify the strongest reasoning.'},
 {id:'1',role:'math',focus:'Check factual and causal accuracy, contradictions and unsupported claims.'},
 {id:'2',role:'coding',focus:'Check examples, applications, exceptions and concrete evidence.'},
 {id:'3',role:'generation',focus:'Check whether the answer addresses the request completely and clearly.'}
];
export const syntheticQuestion='Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.';
export const syntheticGate=t=>/\b(?:yes|emerg\w+|can)\b/i.test(t)&&/\b(?:ant[s]?|bee[s]?|neuron[s]?|flock|swarm|termite[s]?|colony|bird[s]?|school of fish)\b/i.test(t)&&/\b(?:interact\w*|coordinat\w*|communicat\w*|local|collectiv\w*|cooperat\w*)\b/i.test(t)&&!/\b(?:cannot conclude|no explicit information|let me know)\b/i.test(t);
export function completeText(raw){
 let text=String(raw??'').trim().replace(/^(?:answer|response)\s*:\s*/i,'');
 if(!text||/\b(?:let me know|glad I could|happy to help|you've provided|provided reference data|as an AI|any more questions)\b/i.test(text))return '';
 if(!/[.!?。]["”')\]]?$/.test(text)&&!text.endsWith(String.fromCharCode(96))){
  const end=[...text.matchAll(/[.!?。](?=\s|$)/g)].at(-1);if(end)text=text.slice(0,end.index+1);
 }
 return quality(text,'generation').length?'':text.slice(0,1800);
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
