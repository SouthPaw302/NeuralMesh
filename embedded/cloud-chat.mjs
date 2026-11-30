import fs from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {key,open,seal,validate} from '../cloud/lib/protocol.mjs';
import {lock,loadModel,encode} from './cognitive-router.mjs';
import {expandedLock,loadExpanded,inferExpanded} from './expanded-specialists.mjs';
import {classify,verify} from './continuous-learning.mjs';
const exec=promisify(execFile),id=process.env.MESH_REQUEST_ID,k=key(process.env.NEURALMESH_BRIDGE_KEY);
const q=validate(open(process.env.MESH_ENVELOPE,k,id,'request'));
if(q.id!==id||!Number.isFinite(q.issued)||Math.abs(Date.now()-q.issued)>7200000)throw Error('Expired or mismatched task');
const models={},trace=[];
async function load(role){if(models[role])return models[role];const start=Date.now();if(expandedLock[role])models[role]=await loadExpanded(role);else{await exec('python',['models.py','download','--role',role,'--lock','verified-model-lock.json'],{timeout:180000,maxBuffer:2000000});models[role]=await loadModel(role);}trace.push({role,model:(lock[role]??expandedLock[role]).repo,loadMs:Date.now()-start});return models[role];}
let result;
try{
 let role=q.mode,route=null;if(role==='auto'){const p=await load('embedding');const accepted=JSON.parse(await fs.readFile('evidence/stage16/generation-2.json','utf8'));verify(accepted);route=classify(accepted,await encode(p,q.message));role=['vision','audio'].includes(route)||route==='reasoning'&&!q.context?'generation':route;}
 if(role==='reasoning'&&!q.context)throw Error('Document context required');
 const pipe=await load(role),start=Date.now();let output;
 if(role==='generation'){const messages=[{role:'system',content:'You are NeuralMesh, a small experimental assistant. Answer clearly and do not claim abilities you do not have.'},...q.history,{role:'user',content:q.message}];const prompt=pipe.tokenizer.apply_chat_template(messages,{tokenize:false,add_generation_prompt:true});output=await pipe(prompt,{max_new_tokens:96,do_sample:false,return_full_text:false});output=output[0].generated_text.trim();}
 else if(role==='embedding')output={dimensions:384,vector:await encode(pipe,q.message)};
 else if(expandedLock[role])output=await inferExpanded(role,{specialist:role,instruction:q.message.slice(0,500),text:q.message,context:q.context},pipe);
 else output=await pipe(q.message);
 result={id,runId:process.env.GITHUB_RUN_ID,commit:process.env.GITHUB_SHA,role,route,trace,inferenceMs:Date.now()-start,output,qualification:'Unverified model output; independent research trial'};
 }catch{result={id,runId:process.env.GITHUB_RUN_ID,commit:process.env.GITHUB_SHA,error:'Model inference failed or requested context was missing',trace};}
 finally{for(const p of Object.values(models)){try{await p.dispose();}catch{}}}
 await fs.writeFile(process.env.RUNNER_TEMP+'/response.txt',seal(result,k,id,'response')+'\n',{mode:0o600});
