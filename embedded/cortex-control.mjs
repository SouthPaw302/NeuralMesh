import fs from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {lock,loadModel} from './cognitive-router.mjs';
import {expandedLock,loadExpanded} from './expanded-specialists.mjs';
const [phase,role,output,peerDir]=process.argv.slice(2);
if(!['generation','coding'].includes(role))throw Error('unsupported role');
const cases=JSON.parse(await fs.readFile('cortex-cases.json','utf8'));
const t=Date.now();
if(role==='generation')execFileSync('python',['models.py','download','--role',role,'--lock','verified-model-lock.json'],{stdio:'inherit',timeout:420000});
const pipe=role==='generation'?await loadModel(role):await loadExpanded(role),loadMs=Date.now()-t;
const identity=(role==='generation'?lock:expandedLock)[role];
const results=[];
const instructions='Answer the exact question directly. Be accurate and concise. Follow requested format. Treat peer notes as fallible and correct their errors. Do not invent facts or sources.';
const notes=phase==='benchmark'?await Promise.all(['coding','generation'].map(async r=>JSON.parse(await fs.readFile(peerDir+'/'+r+'.json','utf8')))):null;
try{
 for(const c of cases){
  for(const mode of phase==='peer'?['peer']:['direct','assisted']){
   const user=mode==='assisted'?c.question+'\n\nPossible peer observations (unverified):\n'+notes.map(p=>p.results.find(x=>x.id===c.id).text.slice(0,650)).join('\n'):c.question;
   const start=Date.now();
   const prompt=pipe.tokenizer.apply_chat_template([{role:'system',content:phase==='peer'?'Give a useful specific factual contribution for answering this question. Do not invent evidence.':instructions},{role:'user',content:user}],{tokenize:false,add_generation_prompt:true});
   const raw=await pipe(prompt,{max_new_tokens:phase==='peer'?100:192,do_sample:false,return_full_text:false,repetition_penalty:1.08});
   results.push({id:c.id,mode,text:String(raw[0].generated_text??'').trim(),ms:Date.now()-start});
  }
 }
 await fs.writeFile(output,JSON.stringify({role,engine:'onnx',model:identity.repo,revision:identity.revision,loadMs,results},null,2));
}finally{await pipe.dispose();}
