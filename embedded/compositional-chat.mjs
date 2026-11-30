// Bounded, compositional conversation. The plan describes requested outputs, not an internal chain of thought.
// No generated text is executed; evidence is treated as data, not instructions.
const facets=[
 ['mechanism',/\b(?:mechanisms?|how (?:it|they|this|that|the system) works?|how it happens?|how (?:could|does|do|would|can))\b/i,'Explain the mechanism or causal process.'],
 ['example',/\b(?:examples?|illustrat(?:e|ion)|analog(?:y|ies))\b/i,'Give one concrete example of the principle.'],
 ['limitations',/\b(?:limitations?|drawbacks?|weakness(?:es)?|risks?|constraints?|disadvantages?|caveats?)\b/i,'State one meaningful limitation or boundary.'],
 ['benefits',/\b(?:benefits?|advantages?|strengths?)\b/i,'State a benefit and why it matters.'],
 ['comparison',/\b(?:compare|contrast|differences?|versus)\b/i,'Explain the key difference.']
];
export function decompose(message){
 const s=message.trim();
 // Explicit multi-part deliverables only; a normal definition or a single requested example stays on its established path.
 const found=facets.filter(([,re])=>re.test(s));
 if(found.length<2||s.length<35)return null;
 if(!/\b(?:explain|describe|identify|provide|give|state|compare|outline|discuss|what|why|how|imagine|suppose)\b/i.test(s))return null;
 return found.slice(0,4).map(([id,,instruction])=>({id,instruction}));
}
export function evidenceQuery(question){
 // A vocabulary bridge, not an answer or fixture lookup. Relates system-level behavior to recorded experiments.
 return /\b(?:collectiv\w*|emergen\w*|cooperat\w*|interact\w*)\b/i.test(question)&&/\b(?:intelligen\w*|components?|agents?|workers?|networks?|systems?)\b/i.test(question)
 ?question.slice(0,700)+' distributed reasoning cooperative computation task decomposition model workers verification limitations'
 :question.slice(0,900);
}
export function completeSentences(value){
 const s=String(value??'').trim().replace(/^\s*(?:Answer|Response)\s*:\s*/i,'');
 if(!s)return '';
 // Preserve completed clauses; don't let a token-limit fragment invalidate a useful preceding sentence.
 const end=[...s.matchAll(/[.!?](?=\s|$)/g)].at(-1);
 if(!end)return '';
 const t=s.slice(0,end.index+1).trim();
 return t.length>=25?t:'';
}
const norm=s=>s.toLowerCase().replace(/\s+/g,' ').trim();
const vocab=s=>new Set(s.toLowerCase().match(/[a-z][a-z-]{3,}/g)??[]);
const stop=new Set('about could would should their there which these those explain provide example mechanism limitations identify system describe state meaningful concrete principle answer question given'.split(' '));
function overlap(a,b){const x=[...vocab(a)].filter(w=>!stop.has(w));const y=vocab(b);return x.filter(w=>y.has(w)).length;}
export function selectPassage(records,facet,question){
 const cues={mechanism:/\b(?:dependency|process|cooperat\w*|interact\w*|combin\w*|extract\w*|assign\w*|translat\w*|comput\w*)\b/gi,example:/\b(?:example|case|experiment|results?|benchmark|correct|versus|tested|workers?)\b/gi,limitations:/\b(?:not|limit\w*|only|cannot|bounded|no claim|does not|rather than|cost|latency)\b/gi,benefits:/\b(?:improv\w*|gain|benefit|correct|advantage)\b/gi,comparison:/\b(?:versus|whereas|difference|rather than|compared|baseline)\b/gi};
 let choices=[];
 for(const [i,r] of records.entries()){
  const lines=r.body.replace(/\r/g,'').split(/(?<=[.!?])\s+|\n+/).map(x=>x.trim()).filter(x=>x.length>=30&&x.length<=700&&!/^[[#|]/.test(x));
  for(const sentence of lines){
   const n=(sentence.match(cues[facet.id]??/$^/g)??[]).length;
   const rel=overlap(question,sentence);
   const score=Math.min(n,5)*2+Math.min(rel,5)+(r.similarity??0)*2-i*.1;
   if(n>0)choices.push({sentence,record:r,score});
  }
 }
 choices.sort((a,b)=>b.score-a.score||a.sentence.localeCompare(b.sentence));
 return choices[0]??null;
}
export async function compose({question,facets,records=[],context='',generate,extract,flags}){
 const accepted=[],failures=[],used=new Map(),seen=new Set();
 // Only the caller's reference or retrieved public source text is included. No hidden owner memory in public evidence.
 const pool=context?[{id:'supplied',title:'Supplied reference',body:context,confidence:'user-supplied',locator:null,similarity:1}]:records;
 for(const facet of facets){
  let passage=selectPassage(pool,facet,question);
  let extracted=null;
  if(passage&&extract){
   try{
    const a=await extract(facet,question,passage.sentence);
    if(a&&typeof a.answer==='string'&&a.answer.length>=4&&norm(passage.sentence).includes(norm(a.answer))&&Number.isFinite(a.score)&&a.score>=.1)extracted=a.answer;
   }catch{}
  }
  let generated='';
  try{
   const raw=await generate(facet,question,passage?.sentence??'',extracted);
   const candidate=completeSentences(raw);
   if(candidate&&!flags(candidate).some(x=>['empty','repetition','raw-intermediate','possibly-truncated'].includes(x))&&!seen.has(norm(candidate)))generated=candidate;
  }catch{}
  if(generated)seen.add(norm(generated));
  if(!generated&&!passage){failures.push(facet.id);continue;}
  let evidence=null;
  if(passage){const r=passage.record;let number=used.get(r.id)?.number;
   if(!number){number=used.size+1;used.set(r.id,{number,title:r.title,locator:r.locator,revision:r.revision,confidence:r.confidence});}
   evidence={number,text:passage.sentence,extracted:!!extracted};
  }
  accepted.push({id:facet.id,generated,evidence});
 }
 const titles={mechanism:'Mechanism',example:'Example',limitations:'Limitations',benefits:'Benefits',comparison:'Comparison'};
 const output=accepted.map(a=>{
  let line=titles[a.id]+': '+(a.generated||'The available evidence addresses part of this question.');
  if(a.evidence)line+='\nEvidence ['+a.evidence.number+']: '+a.evidence.text;
  return line;
 }).join('\n\n');
 const sources=[...used.values()];
 const suffix=sources.length?'\n\nSources:\n'+sources.map(s=>'['+s.number+'] '+s.title+(s.locator?' — '+s.locator:' (provided with the question)')).join('\n'):'';
 const missing=failures.length?'\n\nI could not establish a complete '+failures.join(', ')+' response.':'';
 return {output:(output||'I could not establish an answer to the requested parts.')+suffix+missing,sections:accepted.map(a=>({id:a.id,generated:!!a.generated,evidence:!!a.evidence,extractive:!!a.evidence?.extracted})),failures,sources:sources.length};
}
