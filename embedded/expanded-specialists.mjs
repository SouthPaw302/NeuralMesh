import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {digest} from './cognitive-router.mjs';
export const expandedLock=JSON.parse(await fs.readFile('expanded-model-lock.json','utf8'));
export const expandedRoles=Object.keys(expandedLock);
const exec=promisify(execFile);
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const require=(ok,msg)=>{if(!ok)throw Object.assign(new Error(msg),{status:400});};
const clean=(x,n)=>typeof x==='string'&&x.trim()&&x.length<=n;
export function audioBytes(a){
 require(a&&a.encoding==='pcm_s16le'&&a.sample_rate===16000&&typeof a.base64==='string'&&a.base64.length<=1280000,'invalid audio encoding');
 const b=Buffer.from(a.base64,'base64');
 require(b.length>=3200&&b.length<=960000&&b.length%2===0&&b.toString('base64')===a.base64,'invalid audio bytes or duration');
 return b;
}
export function expandedInput(q){
 const role=q.specialist;require(expandedRoles.includes(role),'unknown specialist');
 require(clean(q.instruction,500),'invalid specialist instruction');
 if(role==='audio'){
  audioBytes(q.audio);require(!Object.hasOwn(q,'text')&&!Object.hasOwn(q,'context')&&!Object.hasOwn(q,'image'),'audio only');
  return {specialist:role,instruction:q.instruction,audio:{encoding:'pcm_s16le',sample_rate:16000,base64:q.audio.base64}};
 }
 require(clean(q.text,2000)&&!Object.hasOwn(q,'audio')&&!Object.hasOwn(q,'image'),'invalid specialist text');
 if(role==='reasoning'){require(clean(q.context,4000),'invalid question context');return {specialist:role,instruction:q.instruction,text:q.text,context:q.context};}
 require(!Object.hasOwn(q,'context'),'unexpected context');
 return {specialist:role,instruction:q.instruction,text:q.text};
}
export function expandedDigest(q){
 return q.specialist==='audio'?sha(audioBytes(q.audio)):digest(q.specialist==='reasoning'?{question:q.text,context:q.context}:q.text);
}
export function expandedCanonical(role,q,n){
 switch(role){
 case 'math':case 'coding':return q.text+' '+n[0].generated_text.trim();
 case 'reasoning':return q.text+' Answer: '+n.answer;
 case 'translation':return q.text+' English: '+n[0].translation_text;
 case 'audio':return n.text.trim();
 default:throw Error('unknown expanded role');
 }
}
export function expandedStatus(role){return ['math','coding','translation','audio'].includes(role)?'unverified-model-output':'extractive-model-observation';}
export function validateExpanded(role,q,n){
 const text=x=>typeof x==='string'&&x.trim().length>0&&x.length<=12000;
 switch(role){
 case 'math':case 'coding':assert(Array.isArray(n)&&n.length===1&&text(n[0].generated_text));break;
 case 'reasoning':assert(text(n.answer)&&q.context.includes(n.answer)&&Number.isFinite(n.score)&&n.score>=0&&n.score<=1);break;
 case 'translation':assert(Array.isArray(n)&&n.length===1&&text(n[0].translation_text));break;
 case 'audio':assert(text(n.text));break;
 default:throw Error('unknown role');
 }
}
export async function loadExpanded(role){
 const m=expandedLock[role];assert(m);
 if(process.env.RUNTIME_FETCH_MODELS==='1')await exec('python',['expanded-models.py','download','--role',role],{maxBuffer:4000000,timeout:420000});
 const root=path.resolve('models',m.repo);
 for(const [name,f] of Object.entries(m.artifacts)){
  const p=path.join(root,name);assert.equal((await fs.stat(p)).size,f.bytes);
  const {createReadStream}=await import('node:fs');const h=crypto.createHash('sha256');
  for await(const chunk of createReadStream(p))h.update(chunk);
  assert.equal(h.digest('hex'),f.sha256,name);
 }
 const {pipeline,env}=await import('@huggingface/transformers');
 env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath=path.resolve('models')+'/';
 return pipeline(m.task,m.repo,{device:'cpu',dtype:m.dtype,local_files_only:true});
}
export async function inferExpanded(role,q,pipe,options={}){
 let n;
 if(role==='math'||role==='coding'){
  const prompt=pipe.tokenizer.apply_chat_template([{role:'system',content:role==='math'?'Solve the arithmetic problem. Give the final numerical answer clearly.':'Answer the Python programming request. Return the requested code or expression, without explanation.'},{role:'user',content:q.text}],{tokenize:false,add_generation_prompt:true});
  n=await pipe(prompt,{max_new_tokens:options.maxNewTokens??(role==='math'?512:64),do_sample:false,return_full_text:false,...(options.repetitionPenalty?{repetition_penalty:options.repetitionPenalty}:{})});
 }else if(role==='reasoning')n=await pipe(q.text,q.context);
 else if(role==='translation')n=await pipe(q.text,{max_new_tokens:128});
 else if(role==='audio'){
  const b=audioBytes(q.audio),samples=new Float32Array(b.length/2);
  for(let i=0;i<samples.length;i++)samples[i]=b.readInt16LE(i*2)/32768;
  n=await pipe(samples,{max_new_tokens:128});
 }else throw Error('unknown specialist');
 validateExpanded(role,q,n);return n;
}
