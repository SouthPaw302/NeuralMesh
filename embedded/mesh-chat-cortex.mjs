import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {wholeAnswerFlags,stanceSignals} from './mesh-chat-synthesis.mjs';
import {unitVector} from './mesh-chat-bus.mjs';
import {explicitFormatFlags} from './mesh-chat-stage26.mjs';
import {exactReference,referenceHit} from './mesh-chat-plasticity.mjs';
import {citationPlainText,sourceCitations} from './source-citations.mjs';
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const meta=/\b(?:the user asked|the question is asking|can you provide an example|here(?:'s| is) a general response)\b/i;
export function cortexNotes(q,rows,reviews,vector,activation={},options={}){
 // Keep distinct group contributions, prioritizing direct evidence and examples. No majority vote.
 const usable=[...rows,...reviews.map(x=>({...x,group:'review',slot:'r'+x.slot}))].filter(x=>x.accepted&&unitVector(x.vector)&&!meta.test(x.text)&&!/\?\s*$/.test(x.text)&&stanceSignals(q,x.text).length<=1);
 const ranked=usable.map(x=>({...x,relevance:dot(vector,x.vector),activation:activation[x.synapticTarget??x.slot]??0})).filter(x=>x.relevance>=.15).sort((a,b)=>(.8*b.relevance+.2*b.activation)-(.8*a.relevance+.2*a.activation)||a.slot.localeCompare(b.slot));
 const chosen=[];
 // Preserve one supported dissent/critique before relevance-based filling; similarity is not truth.
 const dissent=ranked.find(x=>(options.falsifiers??[]).includes(x.slot));
 if(dissent)chosen.push(dissent);
 for(const group of ['knowledge','reason','application','critique','review']){
  const candidate=ranked.find(x=>x.group===group);if(candidate&&!chosen.some(x=>x.slot===candidate.slot))chosen.push(candidate);
 }
 for(const x of ranked){if(chosen.length>=6)break;if(!chosen.some(y=>y.slot===x.slot||dot(x.vector,y.vector)>.96))chosen.push(x);}
 return {slots:chosen.map(x=>x.slot),text:chosen.map(x=>'['+x.group+' '+x.slot+'] '+x.text.slice(0,350)).join('\n').slice(0,2600)};
}
// Size the conversational response, not the supplied document or private history.
export function completionBudget(q){
 const s=String(q.message??'').trim();
 return s.length>=160||(s.match(/\?/g)??[]).length>1?768:384;
}
export function invokeCortex(input,timeout=600000){
 return new Promise((resolve,reject)=>{
  const child=spawn('python',['cortex-executive.py'],{stdio:['pipe','pipe','ignore']});
  let output='',settled=false;
  const finish=(err,value)=>{if(settled)return;settled=true;clearTimeout(timer);err?reject(err):resolve(value);};
  const timer=setTimeout(()=>{child.kill();finish(Error('Cortex timeout'));},Math.max(1,Math.min(600000,timeout)));
  child.on('error',()=>finish(Error('Cortex start failed')));
  child.stdout.on('data',x=>{output+=x.toString();if(output.length>64000){child.kill();finish(Error('Cortex response bound'));}});
  child.stdin.on('error',()=>finish(Error('Cortex input failed')));
  child.on('close',code=>{try{assert.equal(code,0);const v=JSON.parse(output);assert.equal(typeof v.text,'string');assert(v.text.length<16000);finish(null,v);}catch{finish(Error('Cortex generation failed'));}});
  child.stdin.end(JSON.stringify(input));
 });
}
export function cortexAnswerFlags(q,result,records=[]){
 const flags=[...wholeAnswerFlags(q,citationPlainText(result.text)),...explicitFormatFlags(q.message,citationPlainText(result.text))];
 flags.push(...sourceCitations(q,records,result.text).flags);
 if(result.error)flags.push('cortex-inference-failed');
 if(result.finish==='length')flags.push('truncated');
 return [...new Set(flags)];
}
// An explicit choice-only request is complete without sentence punctuation.
export function reasoningAnswerFlags(q,result){
 const flags=cortexAnswerFlags(q,result);
 const choices=q.message.trim().match(/\b(?:Reply|Answer|Respond) with exactly ([A-Z][A-Z0-9]*(?: [A-Z0-9]+){0,4}) or ([A-Z][A-Z0-9]*(?: [A-Z0-9]+){0,4}), without punctuation or any other text[.!]?$/);
 if(!choices||choices[1]===choices[2])return flags;
 if(!choices.slice(1).includes(result.text.trim()))return [...new Set([...flags,'explicit-choice-format'])];
 return flags.filter(flag=>flag!=='empty-or-incomplete'&&flag!=='missing-direct-stance');
}
export function assessCortex(q,result,vector,queryVector,records=[]){
 const flags=cortexAnswerFlags(q,result,records);
 if(!unitVector(vector)||dot(vector,queryVector)<.15)flags.push('low-topic-relevance');
 return [...new Set(flags)];
}
export function synthesisSources(q,records){
 return [q.context??'',...records.map(r=>r.body)].map(s=>s.trim()).filter(Boolean);
}

function claims(text){
 return citationPlainText(text).split(/(?<=[.!?])\s+|\n+/).map(s=>s.trim().replace(/^(?:#{1,6}|[-*>])\s+/,'').replace(/[.!?]+$/,'').replace(/\*\*/g,'').replace(/\s+/g,' ').toLowerCase()).filter(Boolean);
}

const literalValue=value=>/^[a-z0-9-]+(?: [a-z0-9-]+){0,3}$/.test(value)
 && !/\b(?:and|or|not|no|only|either|except|unless|if|when|but|as|with|without|none|unknown|pending|optional|deprecated|unavailable|instead)\b/.test(value);

// Only complete, single-value answers to an explicit current-document lookup can
// stop the cascade. Other source material still goes through the synthesis gate.
function currentDocumentHit(q,text,sources){
 if(q.mode!=='auto'||q.history?.length)return false;
 const question=q.message.trim().match(/^For the ([a-z0-9][a-z0-9 -]{0,59}), (?:which|what) ([a-z][a-z -]{0,30}) does the current ([a-z][a-z0-9 -]{0,39}) specify\?\s+(?:reply|answer) (?:with|in) one complete sentence(?: containing the specified [a-z -]+ and no alternatives)?\.?$/i);
 if(!question)return false;
 const [,subject,field,document]=question.map(part=>part.toLowerCase());
 if(!literalValue(field)||/\b(?:and|or)\b/.test(subject))return false;
 const input=sources.flatMap(claims);
 const current=input.filter(line=>{
  const retired=line.match(/^(?:(?:the|a) )?(?:superseded|withdrawn|obsolete|retired) (?:draft|edition|version|notice|bulletin) specified (.+)$/);
  return !retired||!literalValue(retired[1]);
 });
 if(!current.length)return false;
 const suffix=' for the '+subject;
 const prefixes=[`the current ${subject} ${document} specifies `,`the current ${document} specifies `];
 const values=new Set();
 for(const line of current){
  const prefix=prefixes.find(candidate=>line.startsWith(candidate));
  if(!prefix)return false;
  const tail=line.slice(prefix.length);
  if(prefix===prefixes[1]&&!tail.endsWith(suffix))return false;
  const value=tail.endsWith(suffix)?tail.slice(0,-suffix.length):tail;
  if(!literalValue(value))return false;
  values.add(value);
 }
 if(values.size!==1||!/^The [^\r\n.!?]+\.$/i.test(text.trim()))return false;
 const [value]=values,answer=claims(text)[0];
 return prefixes.some(prefix=>answer===prefix+value||answer===prefix+value+suffix)
  || answer===`the current ${document} for the ${subject} specifies ${value}`;
}

export function cortexRouting(q,baseline,sources,{synthetic=false}={}){
 if(synthetic)return {assist:true,reason:'synthetic-mesh-proof'};
 if(!sources.length)return {assist:false,reason:'no-checkable-evidence'};
 const exact=exactReference(q);
 if(!baseline.flags.length&&(currentDocumentHit(q,baseline.text,sources)
  || (exact&&referenceHit(baseline.text,exact)===true)))return {assist:false,reason:'verified-source-answer'};
 return {assist:true,reason:baseline.flags.length?'independent-quality-gate':'source-answer-unverified'};
}

export function hasSupportedObservation(q,text,baseline,sources){
 const reference=exactReference(q);
 if(reference&&referenceHit(baseline,reference)!==true)return true;
 const before=new Set(claims(baseline)),evidence=new Set(sources.flatMap(claims));
 const notes=text.replace(/^\[[^\]\n]+\] /gm,'');
 return claims(notes).some(claim=>evidence.has(claim)&&!before.has(claim));
}

function supportedRevision(q,independent,assisted,sources){
 const reference=exactReference(q);
 if(reference&&referenceHit(assisted,reference)===true)return referenceHit(independent,reference)!==true;
 const before=new Set(claims(independent)),after=new Set(claims(assisted));
 const evidence=new Set(sources.flatMap(claims));
 const additions=[...after].filter(claim=>!before.has(claim));
 return additions.length>0&&additions.every(claim=>evidence.has(claim))&&[...before].every(claim=>after.has(claim));
}

export function chooseCortex(q,independent,assisted,{sources=[],synthetic=false,analytical=false}={}){
 const a=independent&&!independent.flags.length,b=assisted&&!assisted.flags.length;
 if(a&&b){
  const directions=new Set([...stanceSignals(q,independent.text),...stanceSignals(q,assisted.text)]);
  if(directions.size>1)return {winner:independent,reason:'cortex-disagreement'};
 }
 if(b&&analytical)return {winner:assisted,reason:'analytical-assisted'};
 if(b&&(synthetic||supportedRevision(q,a?independent.text:'',assisted.text,sources)))return {winner:assisted,reason:'supported-assisted'};
 if(a)return {winner:independent,reason:'independent-fallback'};
 return {winner:null,reason:'no-coherent-cortex-answer'};
}
