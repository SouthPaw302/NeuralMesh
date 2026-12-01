// Bounded executive decomposition; no extra planning-model invocation.
// Each task is a reproducible, scoped assignment, not a second copy of chat.
import {slotsFor,exampleRequested} from './mesh-chat-contract.mjs';
import {mathIntent} from './cloud-executive.mjs';

const clean=s=>String(s??'').replace(/\s+/g,' ').trim();
const requestVerb=/\b(?:explain|compare|describe|analy[sz]e|evaluate|identify|recommend|outline|list|summarize|find|diagnose|propose|design|write|give|show|suggest|assess|tell)\b/i;
const exampleOnly=/^(?:please\s+)?(?:explain|illustrate|show|give|include|provide)(?: it| this| us| me)?\s+(?:(?:with|using)\s+)?(?:an?\s+)?(?:example|analogy|illustration)\b/i;
const followup=/^(?:why|how so|what about that|tell me more|continue|go on|expand on that|and then|what next|what is next|what do you mean|elaborate|why is that)(?:[.!?]|\s)*$/i;
export function requestFacets(q){
 const raw=q.message.trim();
 const split=raw.split(/(?<=\?)\s+|[;\n]+|(?<=\.)\s+(?=(?:please\s+)?(?:explain|compare|describe|analy[sz]e|evaluate|identify|recommend|outline|list|summarize|find|diagnose|propose|design|write|give|show|suggest|assess|tell)\b)|\s+(?:and|also)\s+(?=(?:please\s+)?(?:explain|compare|describe|analy[sz]e|evaluate|identify|recommend|outline|list|summarize|find|diagnose|propose|design|write|give|show|suggest|assess|tell)\b)/i).map(clean).filter(Boolean);
 const substantive=[...new Set(split.filter(s=>!exampleOnly.test(s)))];
 let facets=(substantive.length?substantive:[clean(raw)]).slice(0,4).map(s=>s.slice(0,1000));
 if(followup.test(raw)){
  const previous=[...(q.history??[])].reverse().find(x=>x.role==='user'&&clean(x.content).length>=8&&!followup.test(clean(x.content)));
  if(previous)facets=[(clean(raw)+' — previous user topic: '+clean(previous.content)).slice(0,1000)];
 }
 return facets;
}
export function taskProfile(text,q){
 const s=clean(text);
 if(/\b(?:compare|versus|vs\.?|tradeoffs?|pros and cons|advantages and disadvantages|which is better|difference between|alternatives?)\b/i.test(s))return 'comparison';
 if(/\b(?:diagnose|debug|bottleneck|troubleshoot|why .*fail|why .*slow|regressions?|latency|root cause|not working|synchroni[sz]ation|performance problem)\b/i.test(s))return 'diagnosis';
 if(/\b(?:plan|roadmap|steps|design|strategy|propose|recommend|how (?:should|could|can) (?:we|i) (?:build|improve|implement|organize|make|develop))\b/i.test(s))return 'planning';
 if(/\b(?:story|poem|fiction|character|brainstorm|creative|imagine|narrative)\b/i.test(s))return 'creative';
 if(q.context?.trim()||/\b(?:according to|source passage|supplied document|from (?:the|this) (?:text|document|data)|cite the evidence)\b/i.test(s))return 'evidence';
 return 'explanation';
}
const profiles={
 comparison:{
  intent:['generation','Identify the actual alternatives and the user’s comparison criteria; do not choose a winner yet.'],
  reason:['coding','Compare mechanisms using the same criteria for both alternatives; state tradeoffs rather than unrelated descriptions.'],
  knowledge:['generation','Identify distinguishing facts or constraints for each alternative; mark missing information.'],
  application:['generation','Describe a concrete situation where one alternative is preferable and why.'],
  critique:['coding','Look for unfair comparisons, hidden assumptions and conditions that reverse the result.']},
 diagnosis:{
  intent:['generation','Identify the observed symptom, affected component and success condition; distinguish observations from interpretations.'],
  reason:['coding','Trace a plausible causal path and identify the dependency or bottleneck that would explain the symptom.'],
  knowledge:['generation','Separate observed measurements from hypotheses; specify which evidence supports the diagnosis.'],
  application:['coding','Suggest one targeted diagnostic check or reversible mitigation with an observable expected result.'],
  critique:['coding','Identify competing causes or confounders and a test that could falsify the proposed diagnosis.']},
 planning:{
  intent:['generation','Extract the requested outcome, constraints and what must be preserved.'],
  reason:['coding','Identify dependencies, ordering and the critical path toward the requested outcome.'],
  knowledge:['generation','Identify relevant existing capabilities, prerequisites and constraints; avoid inventing resources.'],
  application:['generation','Propose a specific actionable milestone with a measurable acceptance condition.'],
  critique:['coding','Identify failure modes, rollback requirements and a way to verify improvement.']},
 creative:{
  intent:['generation','Identify the requested creative form, tone and constraints.'],
  reason:['generation','Develop a distinct coherent narrative or conceptual direction consistent with the request.'],
  knowledge:['generation','Maintain continuity of the supplied setting, characters and constraints; do not invent conflicting canon.'],
  application:['generation','Provide an original concrete scene, motif, illustration or concept that fits the request.'],
  critique:['coding','Check coherence, consistency, originality and requested constraints without rewriting the entire work.']},
 evidence:{
  intent:['generation','Identify the claim or question that must be answered from the supplied material.'],
  reason:['coding','Connect supported statements to the question and distinguish direct evidence from inference.'],
  knowledge:['generation','Find a specific relevant statement in the supplied evidence; do not treat unrelated notes as proof.'],
  application:['generation','Explain a practical implication supported by the supplied material.'],
  critique:['coding','Identify what the source does not establish, conflicting passages and uncertainty.']},
 explanation:{
  intent:['generation','Identify the concept and the exact scope of the question.'],
  reason:['coding','Explain the mechanism or relationship that directly answers this question.'],
  knowledge:['generation','Identify a relevant factual or conceptual building block; distinguish uncertainty.'],
  application:['generation','Provide a concrete example or application that illustrates the concept.'],
  critique:['coding','Identify a misconception, boundary case or missing qualification relevant to the question.']}
};
const factQuestion=/^(?:please\s+)?(?:who|when|where|which|what (?:is|was|are|were|name|number|date)|how many)\b/i;
const extractable=s=>factQuestion.test(s)&&!/\b(?:why|explain|compare|recommend|should|tradeoffs?|summari[sz]e)\b/i.test(s);
const evidenceStop=new Set('according answer are document many name number source supplied the value was were what when where which who'.split(' '));
const evidenceTerms=text=>new Set((text.toLowerCase().match(/[\p{L}\p{N}]{3,}/gu)??[]).filter(word=>!evidenceStop.has(word)));

export function decompose(q,records=[]){
 const facets=requestFacets(q),selected=slotsFor(q),offsets={intent:0,reason:1,knowledge:2,application:0,critique:1};
 const source=clean(q.context),memory=records.filter(r=>clean(r.body)).slice(0,4);
 const sourceTerms=memory.map(r=>evidenceTerms(r.title+' '+r.body)),assignedEvidence=new Set();
 const counts={};
 return selected.map(s=>{
  const i=counts[s.group]??0;counts[s.group]=i+1;
  const facetIndex=(offsets[s.group]+i)%facets.length,focus=facets[facetIndex],profile=taskProfile(focus,q);
  const [preferred,goal]=profiles[profile][s.group];
  let role=preferred,scope='none',sourceIndex=null,question=focus;
  if(s.group==='knowledge'&&extractable(focus)){
   if(source&&!assignedEvidence.has(facetIndex+':document')){
    role='reasoning';scope='document';assignedEvidence.add(facetIndex+':document');
   }else{
    const terms=[...evidenceTerms(focus)];
    const match=sourceTerms.map((words,index)=>({index,overlap:terms.filter(term=>words.has(term)).length}))
     .filter(x=>x.overlap&&!assignedEvidence.has(facetIndex+':'+x.index))
     .sort((a,b)=>b.overlap-a.overlap||a.index-b.index)[0];
    if(match){role='reasoning';scope='memory';sourceIndex=match.index;assignedEvidence.add(facetIndex+':'+sourceIndex);}
   }
  }
  if(role!=='reasoning'){
   if(s.group==='reason'&&i===2&&profile==='explanation')role='generation';
   if(s.group==='critique'&&i===3)role='generation';
   if(source||memory.length)scope='context';
  }
  if(s.role==='math'&&mathIntent(q))role='math';
  const exampleAngles=['Find an actual biological or natural example if appropriate; name the system, its parts, and the outcome.','Find an actual engineered or technical example if appropriate; explain its mechanism.','Find an actual everyday example if appropriate; distinguish it from an analogy.','Find a real boundary case or counterexample; state exactly which claim it supports.'];
  const instruction=s.group==='application'&&exampleRequested(q)?exampleAngles[i%4]+' Give one concise concrete example that answers the exact question. Do not invent a scenario or repeat the premise. The user explicitly requested an example.':goal+' '+s.instruction;
  return {id:s.id,group:s.group,role,instruction,focus,facetIndex,profile,scope,sourceIndex,question,budget:s.group==='intent'?96:s.group==='critique'?136:160};
 });
}
export function scopedEvidence(q,records,task){
 const memory=records.filter(r=>clean(r.body)).slice(0,4);
 if(task.scope==='document')return q.context.trim().slice(0,4000);
 if(task.scope==='memory')return String(memory[task.sourceIndex]?.body??'').trim().slice(0,4000);
 return '';
}
export function reviewEvidence(records,tasks,rows,route,limit){
 const memory=records.filter(r=>clean(r.body)).slice(0,4);
 return route.selected.map(id=>{
  const row=rows.find(x=>x.slot===id),task=tasks.find(x=>x.id===id);
  const role=id===route.target?'claim under review':route.edges.find(e=>e.from===id)?.opposite?'competing claim':'peer contribution';
  const source=task.scope==='memory'?memory[task.sourceIndex]:null;
  const label=task.scope==='document'?'\nEvidence: user-supplied document':source?'\nEvidence: '+source.title+[source.locator,source.revision].filter(Boolean).map(x=>' | '+x).join(''):'';
  return '['+id+' '+row.group+' '+role+'] '+row.text.slice(0,limit)+label;
 }).join('\n');
}
export function taskData(q,records,task){
 const bits=['Assigned question or facet:\n'+task.focus];
 if(clean(q.message)!==task.focus)bits.push('Overall user request (for context):\n'+q.message);
 const history=(q.history??[]).slice(-2);
 if(history.length)bits.push('Relevant prior conversation:\n'+history.map(x=>x.role+': '+x.content.slice(0,500)).join('\n'));
 if(task.scope==='context'){
  if(q.context?.trim())bits.push('User-supplied document:\n'+q.context.slice(0,2500));
  const useful=records.filter(x=>clean(x.body)).slice(0,task.group==='knowledge'||task.group==='critique'?4:2);
  if(useful.length)bits.push('Retrieved notes; claims may be unverified:\n'+useful.map(x=>x.title+': '+x.body+' ['+x.confidence+']').join('\n'));
 }
 return bits.join('\n\n');
}
