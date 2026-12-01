import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {wholeAnswerFlags,stanceSignals} from './mesh-chat-synthesis.mjs';
import {unitVector} from './mesh-chat-bus.mjs';
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const meta=/\b(?:the user asked|the question is asking|can you provide an example|here(?:'s| is) a general response)\b/i;
export function cortexNotes(q,rows,reviews,vector,activation={}){
 // Keep distinct group contributions, prioritizing direct evidence and examples. No majority vote.
 const usable=[...rows,...reviews.map(x=>({...x,group:'review',slot:'r'+x.slot}))].filter(x=>x.accepted&&unitVector(x.vector)&&!meta.test(x.text)&&!/\?\s*$/.test(x.text)&&stanceSignals(q,x.text).length<=1);
 const ranked=usable.map(x=>({...x,relevance:dot(vector,x.vector),activation:activation[x.synapticTarget??x.slot]??0})).filter(x=>x.relevance>=.15).sort((a,b)=>(.8*b.relevance+.2*b.activation)-(.8*a.relevance+.2*a.activation)||a.slot.localeCompare(b.slot));
 const chosen=[];
 for(const group of ['knowledge','reason','application','critique','review']){
  const candidate=ranked.find(x=>x.group===group);if(candidate)chosen.push(candidate);
 }
 for(const x of ranked){if(chosen.length>=6)break;if(!chosen.some(y=>y.slot===x.slot||dot(x.vector,y.vector)>.96))chosen.push(x);}
 return {slots:chosen.map(x=>x.slot),text:chosen.map(x=>'['+x.group+' '+x.slot+'] '+x.text.slice(0,350)).join('\n').slice(0,2600)};
}
export function invokeCortex(input){
 return new Promise((resolve,reject)=>{
  const child=spawn('python',['cortex-executive.py'],{stdio:['pipe','pipe','ignore']});
  let output='',settled=false;
  const finish=(err,value)=>{if(settled)return;settled=true;clearTimeout(timer);err?reject(err):resolve(value);};
  const timer=setTimeout(()=>{child.kill();finish(Error('Cortex timeout'));},600000);
  child.on('error',()=>finish(Error('Cortex start failed')));
  child.stdout.on('data',x=>{output+=x.toString();if(output.length>64000){child.kill();finish(Error('Cortex response bound'));}});
  child.stdin.on('error',()=>finish(Error('Cortex input failed')));
  child.on('close',code=>{try{assert.equal(code,0);const v=JSON.parse(output);assert.equal(typeof v.text,'string');assert(v.text.length<16000);finish(null,v);}catch{finish(Error('Cortex generation failed'));}});
  child.stdin.end(JSON.stringify(input));
 });
}
export function assessCortex(q,result,vector,queryVector){
 const flags=wholeAnswerFlags(q,result.text);
 if(result.finish==='length')flags.push('truncated');
 if(!unitVector(vector)||dot(vector,queryVector)<.15)flags.push('low-topic-relevance');
 return [...new Set(flags)];
}
export function chooseCortex(q,independent,assisted){
 const a=independent&&!independent.flags.length,b=assisted&&!assisted.flags.length;
 if(a&&b){
  const directions=new Set([...stanceSignals(q,independent.text),...stanceSignals(q,assisted.text)]);
  if(directions.size>1)return {winner:null,reason:'cortex-disagreement'};
  // Assisted answer is a candidate, not automatically a factual improvement.
  return {winner:assisted,reason:'coherent-assisted'};
 }
 if(b)return {winner:assisted,reason:'assisted-only'};
 if(a)return {winner:independent,reason:'independent-fallback'};
 return {winner:null,reason:'no-coherent-cortex-answer'};
}
