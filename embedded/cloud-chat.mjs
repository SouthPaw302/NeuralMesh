import fs from 'node:fs/promises';
import {captureExperience} from './experience-journal.mjs';
import {invokeCortex,completionBudget,cortexAnswerFlags,reasoningAnswerFlags} from './mesh-chat-cortex.mjs';
import {attributedAnswer,sourceCitations} from './source-citations.mjs';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {key,open,seal,validate} from '../cloud/lib/protocol.mjs';
import {compareBrowserHint} from '../cloud/lib/browser-route-hint.mjs';
import {lock,loadModel,encode} from './cognitive-router.mjs';
import {expandedLock,loadExpanded,inferExpanded} from './expanded-specialists.mjs';
import {completeMathRequest,inferChatMath} from './chat-math.mjs';
import {classify,verify} from './continuous-learning.mjs';
import {choose,explicitFact,cleanHistory,quality,logic,publicIdentity,topicFlag,needsLearnedRoute,conversationRole,conversationInstruction,normalizeOutput,answerFlags,generationBudget,definitionQuestion} from './cloud-executive.mjs';
import {retrieve} from './cloud-memory.mjs';
import {arithmetic} from './fast-arithmetic.mjs';
import {nexusAddition} from '../nexus/n30_1_n35/agent-hook.mjs';
import {publicScience} from './public-science.mjs';
import {candidateFor} from './cloud-learning.mjs';
import {isBrainRequest,brainSearch,brainCommand,brainCorrection} from './brain-intent.mjs';
import {lookup,formatBrain} from './brain-lookup.mjs';
import {conversationPurpose,permittedConversationRecords,conversationPrompt,conversationTopic,relevantHistory,workingHistory} from './memory-boundary.mjs';
import {ipc,acceptedCheckpoint} from './brain-maintenance.mjs';
const exec=promisify(execFile),id=process.env.MESH_REQUEST_ID,k=key(process.env.NEURALMESH_BRIDGE_KEY);
const q=validate(open(process.env.MESH_ENVELOPE,k,id,'request'));
if(q.externalProject)delete process.env.NEURALMESH_BRAIN_DB;
q.history=workingHistory(q.history);
if(q.id!==id||!Number.isFinite(q.issued)||Math.abs(Date.now()-q.issued)>7200000)throw Error('Expired or mismatched task');
const archiveRead=isBrainRequest(q)&&['search','graph'].includes(brainCommand(q));
const command=brainCommand(q);
const models={},trace=[],ops=[],start=Date.now();
async function load(role){if(models[role])return models[role];const st=Date.now();if(expandedLock[role])models[role]=await loadExpanded(role);else{await exec('python',['models.py','download','--role',role,'--lock','verified-model-lock.json'],{timeout:180000,maxBuffer:2000000});models[role]=await loadModel(role);}trace.push({role,model:(lock[role]??expandedLock[role]).repo,loadMs:Date.now()-st});return models[role];}
function count(pipe,output){try{const t=typeof output==='string'?output:output?.[0]?.generated_text??output?.[0]?.translation_text;if(typeof t!=='string')return null;return pipe.tokenizer.encode(t).length;}catch{return null;}}
async function invoke(role,text=q.message,history=[],retry=false,purpose='native'){const pipe=await load(role),st=Date.now();let output;
 if(role==='generation'||purpose==='conversation-synthesis'){const messages=[{role:'system',content:conversationInstruction(q)},...history,{role:'user',content:text}];const prompt=pipe.tokenizer.apply_chat_template(messages,{tokenize:false,add_generation_prompt:true});output=(await pipe(prompt,{max_new_tokens:purpose==='conversation-synthesis'?192:generationBudget(q,retry),do_sample:false,repetition_penalty:definitionQuestion(q)?1.17:1.13,no_repeat_ngram_size:4,return_full_text:false}))[0].generated_text.trim();}
 else if(role==='embedding')output={dimensions:384,vector:await encode(pipe,text)};
 else if(expandedLock[role])output=await inferExpanded(role,{specialist:role,instruction:text.slice(0,500),text,context:q.context},pipe,{maxNewTokens:role==='coding'?(retry?320:256):undefined,repetitionPenalty:role==='coding'?1.08:undefined});
 else output=await pipe(text);
 const rawTokens=count(pipe,output);output=normalizeOutput(purpose==='conversation-synthesis'?'generation':role,text,output);const flags=answerFlags(text,output,purpose==='conversation-synthesis'?'generation':role);ops.push({role,purpose,inferenceMs:Date.now()-st,outputTokens:rawTokens,returnedTokens:count(pipe,output),flags,retry});return {output,flags};}
let brainGraph=null,result,route=null,role=q.mode,plan=null,learning={candidates:0,promoted:false,reason:'no-feedback'},memoryWrite=null,recalled=0,qualification='Unverified model output; independent research trial',completion;
try{
 const initialPlan=choose(q,null);
 let cp;if(!['identity','public-science'].includes(initialPlan.role)&&!isBrainRequest(q)&&(needsLearnedRoute(q)||q.feedback?.length)){const p=await load('embedding');cp=JSON.parse(await fs.readFile('evidence/stage16/generation-2.json','utf8'));verify(cp);if(process.env.NEURALMESH_BRAIN_DB){try{cp=await acceptedCheckpoint(process.env.NEURALMESH_BRAIN_DB)??cp;}catch{}}if(q.feedback?.length){try{const c=await candidateFor(cp,q.feedback,p);cp=c.checkpoint;learning=c.stats;}catch{learning={candidates:q.feedback.length,promoted:false,reason:'candidate-evaluation-failed'};}}if(needsLearnedRoute(q)||q.feedback?.length)route=classify(cp,await encode(p,q.message));}
 plan=route?choose(q,route):initialPlan;role=plan.role;let output,checks=[],origin;
 if(role==='document-quote'){
  output=plan.answer;plan={role,reason:plan.reason};qualification='Verbatim answer from the supplied document';
 }else if(role==='public-science'){
  const science=publicScience(q);output=science.answer;qualification=science.status==='matched'?'Dated public source lookup; deterministic citation; no model inference':'No supported source record; no model inference';
 }else if(role==='knowledge'&&command==='correct'&&!brainCorrection(q)){
  output='Use Second Brain: correct <request ID>: <owner-confirmed lesson>.';
  qualification='Correction command help';
 }else if(role==='knowledge'&&['remember','learn','correct'].includes(command)){
  try{
   const receipt=JSON.parse(await fs.readFile(process.env.RUNNER_TEMP+'/brain-write-receipt.json','utf8'));
   if(process.env.NEURALMESH_WRITE_COMMITTED!=='true'||receipt.command!==command)throw Error();
   if(command==='remember')output='Your explicit memory has been committed to the permanent Second Brain.';
   else if(command==='correct')output='Owner-confirmed lesson saved in Second Brain and linked to the original interaction.';
   else{learning=receipt.learning;output=learning.promoted?'Evaluated router improvement accepted and saved.':'Candidate did not pass the improvement gate; accepted checkpoint retained.';}
   qualification='Verified durable Second Brain write';
  }catch{output=command==='correct'?'Correction was not saved. Check that the original request is available in Second Brain history.':'Permanent write was not confirmed; no successful save is claimed.';qualification='Write unavailable';}
 }
 else if(role==='knowledge'&&brainCommand(q)==='graph'){try{brainGraph=await ipc('graph',process.env.NEURALMESH_BRAIN_DB);output='Loaded the current self-knowledge graph ('+brainGraph.nodes.length+' nodes, '+brainGraph.edges.length+' links).';qualification='Private database graph';}catch{output='Second Brain graph unavailable.';}}
 else if(role==='knowledge'){
  let found;const {query,answer,...scope}=brainSearch(q);
  try{
   if(scope.purpose==='wiki-history'){
    const row=await ipc('wiki-history',process.env.NEURALMESH_BRAIN_DB,{query});
    found={status:row?'matched':'no-match',records:row?[row]:[],method:'exact-revision',purpose:'wiki-history'};
   }else{
    const exact=scope.purpose==='wiki'&&!answer&&/^[a-z][a-z0-9-]{0,39}$/.test(query)
     ?await ipc('wiki-exact',process.env.NEURALMESH_BRAIN_DB,{query}):null;
    found=exact?{status:'matched',records:[exact],method:'exact-wiki-page',purpose:'wiki'}
     :await lookup(process.env.NEURALMESH_BRAIN_DB,query,async t=>encode(await load('embedding'),t),{...scope,strict:!!answer});
   }
  }catch{found={status:'unavailable',records:[],method:'none'};}
  output=formatBrain(found);recalled=found.records.length;qualification='Private Second Brain: '+found.method;
  if(answer&&found.records.length){
   const request={...q,message:query+' Cite sources.',context:'',history:[],memory:[],feedback:[]};
   const records=found.records.map(r=>({...r,category:'general'}));
   try{
    const a=await invokeCortex({question:conversationPrompt(request,records),notes:'',mode:'independent',answerBudget:completionBudget(request)});
    trace.push({role:'cortex',model:a.model,loadMs:a.loadMs});
    const flags=cortexAnswerFlags(request,a,records);
    const cited=sourceCitations(request,records,a.text);
    ops.push({role:'cortex',purpose:'explicit-wiki-answer',inferenceMs:a.inferenceMs,flags,attempts:a.attempts??[]});
    if(!flags.length&&!cited.flags.length&&cited.sources.length){
     output=attributedAnswer(request,records,a.text);qualification='Exact quoted wiki evidence; project-scoped';
    }else output='A supported direct answer was not verified. Related excerpts follow.\n\n'+output;
   }catch{output='Wiki answer generation unavailable. Retrieved excerpts follow.\n\n'+output;}
  }
 }
 else if(role==='arithmetic'){const a=arithmetic(q.message);output=a.answer;checks=[];qualification='Deterministic exact arithmetic; no model inference';const n=await nexusAddition(q,output,'chat');if(n)ops.push({role:'nexus',purpose:'verified-addition',verified:n.verified});}
 else if(role==='identity'){output=publicIdentity;qualification='Configured runtime identity';}
 else if(role==='memory-write'){const text=explicitFact(q.message);if(!text)throw Error('empty fact');memoryWrite={id,text};output='Recorded your supplied statement: '+text+'\nIt is a user-provided fact, not independently verified. Keep memory enabled in this browser to retain it between chats.';qualification='Explicit user statement';}
 else if(role==='memory-read'){const facts=[...(q.memory??[])];for(const x of q.history.filter(x=>x.role==='user'&&/^(remember|retain|store|save) (this|the following)[:\s]/i.test(x.content))){const text=explicitFact(x.content);if(text&&!facts.some(y=>y.text===text))facts.push({id:'history-'+facts.length,text});}const pipe=await load('embedding');const found=await retrieve(facts,q.message,pipe);let saved=[];if(process.env.NEURALMESH_BRAIN_DB)try{saved=(await lookup(process.env.NEURALMESH_BRAIN_DB,q.message,t=>encode(pipe,t),{purpose:'memory',strict:true})).records;}catch{}const combined=[...new Set([...found.map(x=>x.text),...saved.map(x=>x.body)])];recalled=combined.length;output=combined.length?'From your explicitly saved memory:\n'+combined.map(x=>'- '+x).join('\n'):'I do not have a matching saved fact in the available memory.';qualification='Retrieved owner-provided statements or reviewed lessons; not independent verification';}
 else if(role==='unverified-event'){output='I cannot verify that event from the information available to me. I have no external research access in this session. Please provide a source or reference passage so I can investigate it.';qualification='Evidence limitation';}
 else if(role==='math'){
  const startMath=Date.now();
  const answer=await completeMathRequest(q.message,async (text,parts)=>inferChatMath(text,parts,await load('math')));
  output=answer.parts.length===1&&answer.status==='complete'&&answer.finish!=='exact'?[{generated_text:answer.output}]:answer.output;
  checks=[...answer.flags,...answerFlags(q.message,output,'math')];
  completion={status:answer.status,parts:answer.parts.map(({part,status})=>({part,status}))};
  ops.push({role:'math',purpose:'native',inferenceMs:Date.now()-startMath,outputTokens:answer.tokens,finish:answer.finish,flags:checks,retry:false});
  if(answer.finish==='exact'&&answer.parts.length===1){const n=await nexusAddition(q,answer.parts[0].answer,'specialist');if(n)ops.push({role:'nexus',purpose:'verified-addition',verified:n.verified});}
  qualification=answer.finish==='exact'?'Deterministic arithmetic':answer.status==='complete'?'All math parts answered. Model calculations are unverified.':'One or more requested math parts remain unresolved.';
 }
 else if(role==='reasoning'&&!q.context.trim()){
  // The extractive QA model needs a document. Standalone reasoning uses the pinned Cortex model.
  const a=await invokeCortex({question:conversationPrompt(q,[]),notes:'',mode:'independent',answerBudget:completionBudget(q)});
  if(typeof a.model!=='string'||!a.model.trim())throw Error('Missing Cortex model identity');
  trace.push({role:'cortex',model:a.model,loadMs:a.loadMs});
  checks=reasoningAnswerFlags(q,a);
  ops.push({role:'cortex',purpose:'standalone-reasoning',inferenceMs:a.inferenceMs,flags:checks,attempts:a.attempts??[]});
  output=checks.length?'I could not produce a reliable answer in the requested format.':a.text.trim();
  if(!checks.length)origin='independent-cortex';
  qualification=checks.length?'Quality gate rejected Cortex reasoning':'Independent Cortex reasoning; factual claims not independently verified';
 }
 else if(role==='generation'&&q.checkpoint==='smollm'){
  const a=await invoke('generation',q.message,cleanHistory(q.history));
  checks=a.flags;output=checks.length?'Selected checkpoint did not produce a qualified answer.':a.output;
  qualification='Explicit SmolLM2 checkpoint; no alternate model fallback';
 }
 else if(role==='generation'){
  let records=[];if(process.env.NEURALMESH_BRAIN_DB)try{const found=await lookup(process.env.NEURALMESH_BRAIN_DB,conversationTopic(q),async t=>encode(await load('embedding'),t),{purpose:conversationPurpose,strict:true});records=permittedConversationRecords(found.records);}catch{}
  recalled=records.length;
  const a=await invokeCortex({question:conversationPrompt(q,records),notes:'',mode:'independent',answerBudget:completionBudget(q)});
  trace.push({role:'cortex',model:a.model,loadMs:a.loadMs});
  checks=cortexAnswerFlags(q,a,records);
  ops.push({role:'cortex',purpose:'direct-executive',inferenceMs:a.inferenceMs,flags:checks,attempts:a.attempts??[]});
  output=checks.length?'I could not produce a reliable complete answer. Try rephrasing or choose a specialist mode.':attributedAnswer(q,records,a.text);
  qualification=checks.length?'Quality gate rejected Cortex output':'Independent Cortex output; factual claims not independently verified';
 }
 else if(role==='logic'){const answer=logic(q.message);if(answer){output=answer;qualification='Deterministic set-inclusion counterexample';}else{role='generation';const a=await invoke('coding',q.message,cleanHistory(relevantHistory(q)),false,'conversation-synthesis');output=a.output;checks=a.flags;qualification='Unverified language-model reasoning';}}
 else{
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
 result={id,runId:process.env.GITHUB_RUN_ID,commit:process.env.GITHUB_SHA,role,...(role==='document-quote'?{origin:role}:origin?{origin}:{}),route,browserRouting:compareBrowserHint(q,lock.embedding,cp,route),trace,operations:ops,inferenceMs:Date.now()-start,output,quality:checks,plan,learning,memoryWrite,recalled,qualification,brainGraph,completion};
}catch{result={id,runId:process.env.GITHUB_RUN_ID,commit:process.env.GITHUB_SHA,error:'Model inference failed or requested context was missing',role,route,trace,operations:ops,learning};}
finally{for(const p of Object.values(models)){try{await p.dispose();}catch{}}}
if(archiveRead||command==='correct'||role==='public-science'){
 if(archiveRead)result.diagnosticOnly=true;
 result.experienceJournal='disabled';
}else result.experienceJournal=await captureExperience(q,result,'runner',k,process.env.RUNNER_TEMP);
result.runAttempt=Number(process.env.GITHUB_RUN_ATTEMPT??1);
await fs.writeFile(process.env.RUNNER_TEMP+'/response.txt',seal(result,k,id,'response')+'\n',{mode:0o600});
// Public repository: only allowlisted operational metadata, never text, embeddings, answers or feedback labels.
console.log(JSON.stringify({schema:'neuralmesh-live-telemetry-v1',role:result.role,learnedRoute:result.route,models:trace,operations:ops,wallMs:Date.now()-start,quality:result.quality??[],modelError:!!result.error,learning:{candidates:learning.candidates,promoted:learning.promoted},recalled}));
