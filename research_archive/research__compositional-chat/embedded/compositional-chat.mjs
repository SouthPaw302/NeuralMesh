// Bounded, compositional conversation. The plan describes requested outputs, not an internal chain of thought.
// No generated text is executed; evidence is treated as data, not instructions.
const facets=[
 ['mechanism',/\b(?:mechanisms?|how (?:it|they|this|that|the system) works?|how it happens?|how (?:could|does|do|would|can)|how (?:an? |the )?[^.!?\n]{1,65} works?)\b/i,'Explain the mechanism or causal process.'],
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
export const projectEvidenceRequested=s=>/\b(?:neural\s*mesh|neuralmesh|our (?:mesh|system|project|architecture|runners)|your (?:mesh|architecture|runners))\b/i.test(s);
const norm=s=>s.toLowerCase().replace(/\s+/g,' ').trim();
const vocab=s=>new Set(s.toLowerCase().match(/[a-z][a-z-]{3,}/g)??[]);
const stop=new Set('about could would should their there which these those explain provide example mechanism limitations identify system describe state meaningful concrete principle answer question given'.split(' '));
function overlap(a,b){const x=[...vocab(a)].filter(w=>!stop.has(w));const y=vocab(b);return x.filter(w=>y.has(w)).length;}
export function selectPassage(records,facet,question){
 const cues={mechanism:/\b(?:dependency|process|cooperat\w*|interact\w*|combin\w*|extract\w*|assign\w*|translat\w*|comput\w*|controller|trigger\w*|starts?|opens?|exceeds?)\b/gi,example:/\b(?:example|case|experiment|results?|benchmark|correct|versus|tested|workers?)\b/gi,limitations:/\b(?:not|limit\w*|only|cannot|bounded|no claim|does not|rather than|cost|latency)\b/gi,benefits:/\b(?:improv\w*|gain|benefit|correct|advantage)\b/gi,comparison:/\b(?:versus|whereas|difference|rather than|compared|baseline)\b/gi};
 let choices=[];
 for(const [i,r] of records.entries()){
  const lines=r.body.replace(/\r/g,'').split(/(?<=[.!?])\s+|\n+/).map(x=>x.trim()).filter(x=>x.length>=30&&x.length<=700&&!/^[[#|]/.test(x));
  for(const sentence of lines){
   const n=(sentence.match(cues[facet.id]??/$^/g)??[]).length;
   const rel=overlap(question,sentence);
   const score=Math.min(n,5)*2+Math.min(rel,5)+(r.similarity??0)*2-i*.1;
   if(n>0&&(r.id==='supplied'||rel>=2))choices.push({sentence,record:r,score});
  }
 }
 choices.sort((a,b)=>b.score-a.score||a.sentence.localeCompare(b.sentence));
 return choices[0]??null;
}
export async function compose({question,facets,records=[],context='',generate,flags}){
 const titles={mechanism:'Mechanism',example:'Example',limitations:'Limitations',benefits:'Benefits',comparison:'Comparison'};
 const pool=context?[{id:'supplied',title:'Supplied reference',body:context,confidence:'user-supplied',locator:null,similarity:1}]:projectEvidenceRequested(question)?records:[];
 const accepted=[],failures=[],used=new Map();
 // A source-backed answer is extractive: the small generator cannot reliably verify its own factual additions.
 // If there is no source, ask the existing instruction model once, rather than three independent calls.
 if(!pool.length){
  let raw='';
  try{raw=String(await generate({id:'all',instruction:'Address each requested part separately. Use these exact labels: '+facets.map(f=>titles[f.id]).join(', ')+'. Give one or two concrete sentences per label.'},question,'',null)??'').trim();}catch{}
  const re=/^\s*(?:\*\*)?(Mechanism|Example|Limitations|Benefits|Comparison)(?:\*\*)?\s*:(?:\*\*)?\s*/gim;
  const hits=[...raw.matchAll(re)];
  for(const facet of facets){
   const i=hits.findIndex(m=>m[1].toLowerCase()===titles[facet.id].toLowerCase());
   const t=i<0?'':completeSentences(raw.slice(hits[i].index+hits[i][0].length,hits[i+1]?.index??raw.length));
   if(t&&!flags(t).some(x=>['empty','repetition','raw-intermediate'].includes(x)))accepted.push({id:facet.id,text:t,generated:true,evidence:false,extractive:false});else failures.push(facet.id);
  }
  // Keep a usable answer even if the model did not follow the formatting contract.
  const fallback=!accepted.length?completeSentences(raw):'';
  const output=accepted.map(a=>titles[a.id]+': '+a.text).join('\n\n')||(fallback&&!flags(fallback).length?fallback:'I could not establish an answer to the requested parts.');
  return {output:output+(failures.length?'\n\nNot separately established: '+failures.join(', ')+'.':''),sections:accepted.map(({text,...a})=>a),failures,sources:0};
 }
 for(const facet of facets){
  const passage=selectPassage(pool,facet,question);
  if(!passage){failures.push(facet.id);continue;}
  const r=passage.record;
  let number=used.get(r.id)?.number;
  if(!number){number=used.size+1;used.set(r.id,{number,title:r.title,locator:r.locator});}
  let text=passage.sentence;
  // Preserve neighboring causal conditions rather than dropping the trigger/action from a mechanism.
  if(facet.id==='mechanism'&&context){
   const sentences=r.body.split(/(?<=[.!?])\s+|\n+/).map(x=>x.trim()).filter(Boolean);
   const idx=sentences.indexOf(passage.sentence);
   const neighbor=sentences[idx+1];
   const previous=sentences[idx-1];
   if(neighbor&&/^(?:when|if|once|then|as a result)\b/i.test(neighbor)&&neighbor.length<=350)text+=' '+neighbor;
   else if(previous&&/^(?:when|if|once|then|as a result)\b/i.test(text)&&previous.length<=350)text=previous+' '+text;
  }
  accepted.push({id:facet.id,text:text+' ['+number+']',generated:false,evidence:true,extractive:true});
 }
 const sources=[...used.values()];
 const output=accepted.map(a=>titles[a.id]+': '+a.text).join('\n\n');
 return {output:(output||'I could not find relevant evidence for these requested parts.')+(sources.length?'\n\nSources:\n'+sources.map(s=>'['+s.number+'] '+s.title+(s.locator?' — '+s.locator:' (provided with the question)')).join('\n'):'')+(failures.length?'\n\nNot established by the available evidence: '+failures.join(', ')+'.':''),sections:accepted.map(({text,...a})=>a),failures,sources:sources.length};
}
