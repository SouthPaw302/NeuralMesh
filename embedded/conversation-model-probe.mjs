import {loadModel} from './cognitive-router.mjs';
import {loadExpanded} from './expanded-specialists.mjs';
import {execFileSync} from 'node:child_process';
const role=process.argv[2],cases=[
 ['collective','Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.'],
 ['thermal','Why does a metal spoon feel colder than a wooden spoon at the same temperature? Give an example.'],
 ['concept','What is the difference between a map and a satellite photograph? Explain briefly.'],
 ['fresh','Why do we see lightning before we hear thunder?'],
 ['fresh2','Does a heavier object always fall faster than a lighter object? Explain.']
];
let model;const start=Date.now();
try{
 if(role==='generation'){execFileSync('python',['models.py','download','--role','generation','--lock','verified-model-lock.json'],{stdio:'ignore'});model=await loadModel(role);}
 else model=await loadExpanded(role);
 console.log('LOAD '+JSON.stringify({role,ms:Date.now()-start}));
 for(const [id,text] of cases){
  const msg=[{role:'system',content:'You are a helpful assistant. Answer accurately and concisely. State the principle first, then explain why. Include a concrete example when requested. If uncertain, say so.'},{role:'user',content:text}];
  const prompt=model.tokenizer.apply_chat_template(msg,{tokenize:false,add_generation_prompt:true});
  const t=Date.now();const answer=(await model(prompt,{max_new_tokens:192,do_sample:false,repetition_penalty:1.12,no_repeat_ngram_size:4,return_full_text:false}))[0].generated_text.trim();
  console.log('MODEL_TRIAL '+JSON.stringify({role,id,ms:Date.now()-t,tokens:model.tokenizer.encode(answer).length,answer}));
 }
}finally{if(model)await model.dispose();}
