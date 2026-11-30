import fs from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {key,open,seal,validate} from '../cloud/lib/protocol.mjs';
import {lock,loadModel,encode} from './cognitive-router.mjs';
import {expandedLock,loadExpanded,inferExpanded} from './expanded-specialists.mjs';
import {classify,verify} from './continuous-learning.mjs';
import {choose,explicitFact,cleanHistory,quality,logic,publicIdentity,topicFlag,needsLearnedRoute,conversationRole,conversationInstruction,normalizeOutput,answerFlags,generationBudget,definitionQuestion} from './cloud-executive.mjs';
import {retrieve} from './cloud-memory.mjs';
import {arithmetic} from './fast-arithmetic.mjs';
import {decompose,evidenceQuery,compose,projectEvidenceRequested} from './compositional-chat.mjs';
import {candidateFor} from './cloud-learning.mjs';
import {isBrainRequest,brainQuery,brainCommand} from './brain-intent.mjs';
import {lookup,formatBrain} from './brain-lookup.mjs';
import {ipc,acceptedCheckpoint} from './brain-maintenance.mjs';
const exec=promisify(execFile),id=process.env.MESH_REQUEST_ID,k=key(process.env.NEURALMESH_BRIDGE_KEY);
const q=validate(open(process.env.MESH_ENVELOPE,k,id,'request'));
if(q.id!==id||!Number.isFinite(q.issued)||Math.abs(Date.now()-q.issued)>7200000)throw Error('Expired or mismatched task');
const models={},trace=[],ops=[],start=Date.now();
async function load(role){if(models[role])return models[role];const st=Date.now();if(expandedLock[role])models[role]=await loadExpanded(role);else{await exec('python',['models.py','download','--role',role,'--lock','verified-model-lock.json'],{timeout:180000,maxBuffer:2000000});models[role]=await loadModel(role);}trace.push({role,model:(lock[role]??expandedLock[role]).repo,loadMs:Date.now()-st});return models[role];}
function count(pipe,output){try{const t=typeof output==='string'?output:output?.[0]?.generated_text??output?.[0]?.translation_text;if(typeof t!=='string')return null;return pipe.tokenizer.encode(t).length;}catch{return null;}}
async function invoke(role,text=q.message,history=[],retry=false,purpose='native'){const pipe=await load(role),st=Date.now();let output;
 if(role==='generation'||purpose==='conversation-synthesis'){const messages=[{role:'system',content:conversationInstruction(q)},...history,{role:'user',content:text}];const prompt=pipe.tokenizer.apply_chat_template(messages,{tokenize:false,add_generation_prompt:true});output=(await pipe(prompt,{max_new_tokens:purpose==='conversation-synthesis'?192:generationBudget(q,retry),do_sample:false,repetition_penalty:definitionQuestion(q)?1.17:1.13,no_repeat_ngram_size:4,return_full_text:false}))[0].generated_text.trim();}
 else if(role==='embedding')output={dimensions:384,vector:await encode(pipe,text)};
 else if(expandedLock[role])output=await inferExpanded(role,{specialist:role,instruction:text.slice(0,500),text,context:q.context},pipe,{maxNewTokens:role==='coding'?(retry?320:256):undefined,repetitionPenalty:role==='coding'?1.08:undefined});
 else output=await pipe(text);
 const rawTokens=count(pipe,output);output=normalizeOutput(purpose==='conversation-synthesis'?'generation':role,text,output);const flags=answerFlags(text,output,purpose==='conversation-synthesis'?'generation':role);ops.push({role,purpose,inferenceMs:Date.now()-st,outputTokens:rawTokens,returnedTokens:count(pipe,output),flags,retry});return {output,flags};}
let brainGraph=null,composition=null,result,route=null,role=q.mode,plan=null,learning={candidates:0,promoted:false,reason:'no-feedback'},memoryWrite=null,recalled=0,qualification='Unverified model output; independent research trial';
try{
 let cp;if(!isBrainRequest(q)&&(needsLearnedRoute(q)||q.feedback?.length)){const p=await load('embedding');cp=JSON.parse(await fs.readFile('evidence/stage16/generation-2.json','utf8'));verify(cp);if(process.env.NEURALMESH_BRAIN_DB){try{cp=await acceptedCheckpoint(process.env.NEURALMESH_BRAIN_DB)??cp;}catch{}}if(q.feedback?.length){try{const c=await candidateFor(cp,q.feedback,p);cp=c.checkpoint;learning=c.stats;}catch{learning={candidates:q.feedback.length,promoted:false,reason:'candidate-evaluation-failed'};}}if(needsLearnedRoute(q)||q.feedback?.length)route=classify(cp,await encode(p,q.message));}
 plan=choose(q,route);role=plan.role;let output,checks=[];
 if(role==='knowledge'&&['remember','learn'].includes(brainCommand(q))){try{const receipt=JSON.parse(await fs.readFile(process.env.RUNNER_TEMP+'/brain-write-receipt.json','utf8'));if(process.env.NEURALMESH_WRITE_COMMITTED!=='true'||receipt.command!==brainCommand(q))throw Error();if(receipt.command==='remember')output='Your explicit memory has been committed to the permanent Second Brain.';else{learning=receipt.learning;output=learning.promoted?'Evaluated router improvement accepted and saved.':'Candidate did not pass the improvement gate; accepted checkpoint retained.';}qualification='Verified durable Second Brain write';}catch{output='Permanent write was not confirmed; no successful save is claimed.';qualification='Write unavailable';}}
 else if(role==='knowledge'&&brainCommand(q)==='graph'){try{brainGraph=await ipc('graph',process.env.NEURALMESH_BRAIN_DB);output='Loaded the current self-knowledge graph ('+brainGraph.nodes.length+' nodes, '+brainGraph.edges.length+' links).';qualification='Private database graph';}catch{output='Second Brain graph unavailable.';}}
 else if(role==='knowledge'){let found;try{found=await lookup(process.env.NEURALMESH_BRAIN_DB,brainQuery(q),async t=>encode(await load('embedding'),t));}catch{found={status:'unavailable',records:[],method:'none'};}output=formatBrain(found);recalled=found.records.length;qualification='Private Second Brain: '+found.method+'; evidence excerpts, not new factual verification';}
 else if(role==='arithmetic'){const a=arithmetic(q.message);output=a.answer;checks=[];qualification='Deterministic exact arithmetic; no model inference';}
 else if(role==='identity'){output=publicIdentity;qualification='Repository capability manifest';}
 else if(role==='memory-write'){const text=explicitFact(q.message);if(!text)throw Error('empty fact');memoryWrite={id,text};output='Recorded your supplied statement: '+text+'\nIt is a user-provided fact, not independently verified. Keep memory enabled in this browser to retain it between chats.';qualification='Explicit user statement';}
 else if(role==='memory-read'){const facts=[...(q.memory??[])];for(const x of q.history.filter(x=>x.role==='user'&&/^(remember|retain|store|save) (this|the following)[:\s]/i.test(x.content))){const text=explicitFact(x.content);if(text&&!facts.some(y=>y.text===text))facts.push({id:'history-'+facts.length,text});}const found=await retrieve(facts,q.message,await load('embedding'));recalled=found.length;output=found.length?'From your supplied memory:\n'+found.map(x=>'- '+x.text).join('\n'):'I do not have a matching saved fact in the memory supplied to this request.';qualification='Retrieved user-provided statements; not external verification';}
 else if(role==='unverified-event'){output='I cannot verify that event from the information available to me. I have no external research access in this session. Please provide a source or reference passage so I can investigate it.';qualification='Evidence limitation';}
 else if(role==='logic'){const answer=logic(q.message);if(answer){output=answer;checks=['set-inclusion-counterexample'];qualification='Deterministic limited deduction rule';}else{role='generation';const a=await invoke('coding',q.message,cleanHistory(q.history),false,'conversation-synthesis');output=a.output;checks=a.flags;qualification='Unverified language-model reasoning';}}
 else if(role==='generation'&&plan.reason==='compositional-intent'){
  const facets=decompose(q.message);let records=[];
  if(!q.context&&projectEvidenceRequested(q.message)&&process.env.NEURALMESH_BRAIN_DB){try{const found=await lookup(process.env.NEURALMESH_BRAIN_DB,evidenceQuery(q.message),async t=>encode(await load('embedding'),t),'public-self');records=found.records.filter(x=>x.scope==='public'&&x.similarity>=.55);}catch{}}
  recalled=records.length;
  const joined=await compose({question:q.message,facets,records,context:q.context,flags:t=>quality(t,'generation'),
   generate:async(facet,question,evidence,span)=>{const pipe=await load('coding'),st=Date.now();const messages=[{role:'system',content:'Answer the user directly. Follow the requested labels and give concrete, concise, complete sentences. Explain causal relationships rather than repeating the question. Do not invent facts; acknowledge uncertainty.'},{role:'user',content:'Question: '+question+'\nRequested part: '+facet.instruction+(evidence?'\nReference: '+evidence+(span?'\nExtracted phrase: '+span:''):'')}];const prompt=pipe.tokenizer.apply_chat_template(messages,{tokenize:false,add_generation_prompt:true});const t=(await pipe(prompt,{max_new_tokens:220,do_sample:false,repetition_penalty:1.13,no_repeat_ngram_size:4,return_full_text:false}))[0].generated_text.trim();ops.push({role:'coding',purpose:'facet-'+facet.id,inferenceMs:Date.now()-st,outputTokens:count(pipe,t),flags:quality(t,'generation'),retry:false});return t;},
   extract:async(facet,question,evidence)=>{const pipe=await load('reasoning'),st=Date.now();const a=await pipe(facet.instruction+' '+question.slice(0,350),evidence);ops.push({role:'reasoning',purpose:'evidence-'+facet.id,inferenceMs:Date.now()-st,outputTokens:null,flags:[],retry:false});return a;}
  });output=joined.output;composition={sections:joined.sections,failures:joined.failures,sources:joined.sources};checks=joined.failures.map(x=>'missing-'+x);qualification=joined.sources?'Extractive answer from supplied or relevant project evidence; no generated factual additions':'Unverified language-model answer; no source verification';
 }
 else{
  if(role==='reasoning'&&!q.context)throw Error('Document context required');
  const h=role==='generation'?cleanHistory(q.history):[];
  const primary=role==='generation'?conversationRole(q):role;
  const purpose=role==='generation'&&primary==='coding'?'conversation-synthesis':'native';
  let a=await invoke(primary,q.message,h,false,purpose);output=a.output;checks=a.flags;
  if(role==='generation'&&checks.length){
    const alternate=q.mode==='generation'?'generation':primary==='coding'?'generation':'coding';
    const b=await invoke(alternate,q.message,h,true,alternate==='coding'?'conversation-synthesis':'native');
    if(b.flags.length<checks.length){output=b.output;checks=b.flags;qualification='Unverified alternative instruction-model answer';}
  }else if(role==='coding'&&checks.length){const b=await invoke(role,q.message,[],true);if(b.flags.length<checks.length){output=b.output;checks=b.flags;}}
  if(['generation','coding'].includes(role)&&checks.some(x=>['empty','repetition','raw-intermediate','unclosed-code','topic-not-addressed','possibly-truncated','missing-example'].includes(x))){output='I could not produce a reliable complete answer. Try rephrasing or choose a specialist mode.';qualification='Quality gate rejected model output';}
 }
 result={id,runId:process.env.GITHUB_RUN_ID,commit:process.env.GITHUB_SHA,role,route,trace,operations:ops,inferenceMs:Date.now()-start,output,quality:checks,plan,learning,memoryWrite,recalled,qualification,brainGraph,composition};
}catch{result={id,runId:process.env.GITHUB_RUN_ID,commit:process.env.GITHUB_SHA,error:'Model inference failed or requested context was missing',role,route,trace,operations:ops,learning};}
finally{for(const p of Object.values(models)){try{await p.dispose();}catch{}}}
await fs.writeFile(process.env.RUNNER_TEMP+'/response.txt',seal(result,k,id,'response')+'\n',{mode:0o600});
// Public repository: only allowlisted operational metadata, never text, embeddings, answers or feedback labels.
console.log(JSON.stringify({schema:'neuralmesh-live-telemetry-v1',role:result.role,learnedRoute:result.route,models:trace,operations:ops,wallMs:Date.now()-start,quality:result.quality??[],composition:result.composition??null,modelError:!!result.error,learning:{candidates:learning.candidates,promoted:learning.promoted},recalled}));
