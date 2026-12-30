'use strict';

const $ = id => document.getElementById(id);
const saved = 'neuralmesh-stage21-history', brain = 'neuralmesh-stage22-memory';
const pendingJobKey='neuralmesh-pending-chat';
const experienceOutbox = new Map();
const inProgress = new Set(['submitted','awaiting-run','queued','waiting','pending','in_progress','result-pending']);
let token = '', messages = [], session = 0, memory = [], feedback = [], lastQuestion = '';
let busy = false, researchBusy = false, sendingExperience = false;

const feed = (label,kind,view) => window.meshCabin?.emit(label,kind,view);
const banner = (id,label,active) => window.meshCabin?.statusText(id,label,active);
const delay = ms => new Promise(resolve=>setTimeout(resolve,ms));

async function api(path, options={}) {
 const response = await fetch('/api/mesh'+path,{
  ...options, headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'}, cache:'no-store'
 });
 const result = await response.json();
 if (!response.ok) throw Object.assign(Error(result.error||'Request failed'),{status:response.status});
 return result;
}

function journalStatus(text) {
 $('experienceStatus').textContent = text;
 $('retryExperience').disabled = !experienceOutbox.size||sendingExperience||!token;
}

async function flushExperience() {
 if (!token||sendingExperience||!experienceOutbox.size) return;
 const current=session;
 sendingExperience=true;
 journalStatus('Submitting local experience journal…');
 try {
  for (const [id,body] of experienceOutbox) {
   if (current!==session||!token) break;
   const response=await api('',{method:'POST',body:JSON.stringify(body),keepalive:true});
   if (current!==session) return;
   if (response.id!==id||response.status!=='queued') throw Error('Unconfirmed journal submission');
   experienceOutbox.delete(id);
  }
  if (current===session) journalStatus('Queued for Drive consolidation · not yet committed');
 } catch {
  if (current===session) journalStatus('Local journal not confirmed · retry available');
 } finally {
  if (current===session) {
   sendingExperience=false;
   $('retryExperience').disabled=!experienceOutbox.size||!token;
  }
 }
}

function queueLocalExperience(answer,message) {
 if (!$('recordExperience').checked) return;
 const id=crypto.randomUUID();
 const text=answer.role==='embedding'?'[Semantic embedding produced; raw vector omitted.]':String(answer.output??'').slice(0,5000);
 experienceOutbox.set(id,{kind:'experience',id,occurredAt:Date.now(),message:message.slice(0,2000),answer:text,role:answer.role,recordExperience:true});
 void flushExperience();
}

function syncControls() {
 $('send').disabled=busy;
 $('brainGraphLoad').disabled=busy;
 document.querySelectorAll('[data-run-control]').forEach(button=>{button.disabled=busy;});
 $('evaluateFeedback').disabled=busy||!feedback.length;
 $('resumeJob').disabled=busy;
}

function pendingJob(job) {
 try {
  if (job===null) return sessionStorage.removeItem(pendingJobKey);
  if (job) return sessionStorage.setItem(pendingJobKey,JSON.stringify(job));
  const savedJob=JSON.parse(sessionStorage.getItem(pendingJobKey)||'null');
  if (/^[0-9a-f-]{36}$/.test(savedJob?.id)&&Number.isSafeInteger(savedJob.started)&&Date.now()-savedJob.started<30*60*1000) return savedJob;
  sessionStorage.removeItem(pendingJobKey);
 } catch {}
 return null;
}

function showJob(state,detail='',resume=false) {
 $('jobState').textContent=state;
 $('jobDetail').textContent=detail;
 $('resumeJob').hidden=!resume;
}

function renderMemory() {
 $('memoryCount').textContent=memory.length+' facts · '+feedback.length+' labels';
 $('memoryView').textContent=memory.length?memory.map(item=>item.text).join('\n\n'):'No saved facts.';
 $('learn').disabled=!lastQuestion;
 syncControls();
}

function saveBrain() {
 try {
  if ($('keepMemory').checked) localStorage.setItem(brain,JSON.stringify({memory,feedback}));
  else localStorage.removeItem(brain);
 } catch {
  $('learnStatus').textContent='Browser storage unavailable';
 }
 renderMemory();
}

function restoreBrain() {
 try {
  const stored=JSON.parse(localStorage.getItem(brain)||'null');
  if (stored) {
   $('keepMemory').checked=true;
   memory=Array.isArray(stored.memory)?stored.memory.slice(-10):[];
   feedback=Array.isArray(stored.feedback)?stored.feedback.slice(-4):[];
  }
 } catch {}
 renderMemory();
}

function labelQuestion() {
 if (!lastQuestion||!token) return;
 const text=lastQuestion.slice(0,300);
 feedback=[...feedback.filter(item=>item.text!==text),{id:crypto.randomUUID(),text,role:$('feedbackRole').value}].slice(-4);
 saveBrain();
 $('learnStatus').textContent='Label saved. Evaluate the candidate here or use it on the next chat request.';
}

function status(text, active=false) {
 $('state').textContent=text;
 $('livePhase').textContent=text;
 $('livePhase').dataset.active=String(active);
}

function writeText(element, value, links=false) {
 const text=String(value??'');
 element.textContent='';
 if (!links || !/https:\/\/[^\s<>"')\]]+/.test(text)) {
  element.textContent=text;
  return;
 }
 let start=0;
 for (const match of text.matchAll(/https:\/\/[^\s<>"')\]]+/g)) {
  const href=match[0].replace(/[.,;!?]+$/,'');
  if (!URL.canParse(href)) continue;
  const url=new URL(href);
  if (url.username||url.password) continue;
  const link=document.createElement('a');
  link.href=url.href;
  link.target='_blank';
  link.rel='noopener noreferrer';
  link.textContent=href;
  element.append(text.slice(start,match.index),link);
  start=match.index+href.length;
 }
 element.append(text.slice(start));
}

function line(role,content,label) {
 const box=document.createElement('div'),name=document.createElement('div'),body=document.createElement('div');
 box.className='bubble '+(role==='assistant'?'assistant':'');
 name.className='role';
 name.textContent=label??(role==='assistant'?'NeuralMesh':'You');
 writeText(body,content,role==='assistant');
 box.append(name,body);
 $('messages').append(box);
 $('messages').scrollTop=$('messages').scrollHeight;
 return box;
}

function save() {
 try {
  if ($('remember').checked) localStorage.setItem(saved,JSON.stringify(messages.slice(-40)));
  else localStorage.removeItem(saved);
 } catch {
  $('progress').textContent='Browser history storage failed';
 }
}

function add(role,content,diagnosticOnly=false,label) {
 messages.push(diagnosticOnly?{role,content,diagnosticOnly}:{role,content});
 line(role,content,label);
 save();
}

function step(n) {
 if (n===-1) for (const id of ['lastRole','lastTime','lastRun']) $(id).textContent='—';
 for (let i=0;i<4;i++) $('s'+i).classList.toggle('on',i<=n);
}

function clearTrace() {
 $('trace').textContent='No task submitted.';
 $('runLink').hidden=true;
 $('runLink').removeAttribute?.('href');
 step(-1);
}

async function connect(event) {
 event?.preventDefault();
 if ($('unlock').disabled) return;
 token=$('token').value.trim();
 if (!token) return;
 $('token').value='';
 $('unlock').disabled=true;
 $('loginStatus').textContent='Checking connection…';
 try {
  await api('?health=1');
  $('login').hidden=true;
  $('chat').hidden=false;
  status('Connected');
  window.meshCabin?.connected(true);
  restoreBrain();
  try {
   const history=JSON.parse(localStorage.getItem(saved)||'[]');
   if (Array.isArray(history)&&history.length) {
    $('remember').checked=true;
    messages=history.filter(item=>['user','assistant'].includes(item.role)&&typeof item.content==='string').slice(-40);
    $('messages').replaceChildren();
    for (const item of messages) line(item.role,item.content);
   }
  } catch {}
  window.meshCabin?.show('chat',false);
  $('prompt').focus?.();
  feed('Workspace connected','mesh','activity');
  if (pendingJob()) void resumeJob();
 } catch (error) {
  token='';
  $('loginStatus').textContent=error.message;
  status('Locked');
 } finally {
  $('unlock').disabled=false;
 }
}

async function refreshNexus() {
 const current=session, proofToken=token;
 if (!proofToken) return;
 const button=$('nexusRefresh'), status=$('nexusStatus'), list=$('nexusModelList');
 button.disabled=true;status.textContent='Checking Nexus…';list.replaceChildren();
 try {
  const response=await fetch('/api/nexus',{headers:{Authorization:'Bearer '+proofToken},cache:'no-store'});
  const value=await response.json();
  if(current!==session||token!==proofToken)return;
  if(!response.ok)throw Error('Nexus unavailable');
  if(value.state==='disabled'){status.textContent='Not connected — remote Nexus is disabled in this deployment.';return;}
  if(value.state!=='connected'||!value.research)throw Error('Unconfirmed Nexus state');
  const r=value.research,j=r.jobs;
  status.textContent=`Nexus connected · ${r.model_count} model records · ${j.done??0} completed · ${j.running??0} running · ${j.queued??0} queued`;
  for(const m of r.models){const item=document.createElement('li');item.textContent=`${m.backend} · ${m.integrity?'integrity verified':'integrity unavailable'} · review only`;list.append(item);}
 } catch {
  if(current===session&&token===proofToken)status.textContent='Nexus unavailable or not authorized';
 } finally {if(current===session&&token===proofToken)button.disabled=false;}
}
function lock() {
 $('nexusStatus').textContent='Not checked';$('nexusModelList').replaceChildren();$('nexusRefresh').disabled=false;
 session++;
 if($('evidenceGateInput')){$('evidenceGateInput').value='';$('evidenceGateResult').textContent='';$('evidenceGateResult').hidden=true;$('evidenceGateStatus').textContent='Not tested';$('evidenceGateTest').disabled=false;$('evidenceGateSubmit').disabled=false;}
 if($('routingInput')){$('routingInput').value='';$('routingResult').textContent='';$('routingResult').hidden=true;$('routingStatus').textContent='Not checked';$('routingSubmit').disabled=false;$('routingStatusCheck').disabled=false;}
 token='';
 busy=false;
 researchBusy=false;
 sendingExperience=false;
 experienceOutbox.clear();
 pendingJob(null);
 showJob('No job in this tab.');
 journalStatus('Session locked · unsubmitted local records cleared');
 window.meshLocal?.stop();
 window.meshCabin?.reset();
 window.meshCabin?.connected(false);
 window.meshGraph?.clear();
 $('localEnabled').checked=false;
 $('compareLocalRoute').checked=false;
 $('localLoad').disabled=false;
 $('localStatus').textContent='Off';
 banner('browserState','Off');
 $('researchRun').disabled=false;
 $('meshPilotRun').disabled=false;
 $('researchLink').hidden=true;
 $('researchLink').removeAttribute?.('href');
 $('researchState').textContent='Ready to submit';
 banner('researchBanner','Ready to submit');
 $('chat').hidden=true;
 $('login').hidden=false;
 $('loginStatus').textContent='';
 $('messages').replaceChildren();
 messages=[]; memory=[]; feedback=[]; lastQuestion='';
 for (const id of ['prompt','context','brainQuery','brainProject','brainMemoryText','correctionId','correctionText','webQuery']) $(id).value='';
 for (const id of ['brainResults','scienceResult','toolResult']) {
  $(id).textContent='';
  $(id).hidden=true;
 }
 clearTrace();
 renderMemory();
 status('Locked');
 $('token').focus?.();
}

function newChat() {
 if (busy||!token) return;
 messages=[];
 lastQuestion='';
 $('prompt').value='';
 $('context').value='';
 $('contextDetails').open=false;
 $('messages').replaceChildren();
 clearTrace();
 $('progress').textContent='Ready';
 renderMemory();
 save();
 window.meshCabin?.show('chat',false);
 $('prompt').focus?.();
}

async function checkConnection() {
 if (!token) return;
 const current=session, button=$('recheckConnection');
 button.disabled=true;
 banner('connectionState','Checking…',true);
 try {
  await api('?health=1');
  if (current!==session) return;
  window.meshCabin?.connected(true);
  feed('GitHub workflow is reachable','mesh','activity');
 } catch (error) {
  if (current!==session) return;
  banner('connectionState','Connection check failed');
  $('ownerAccountState').textContent='Connection check failed';
  feed(error.message,'warning','activity');
 } finally {
  button.disabled=false;
 }
}

function localStatus(label,bannerText,active=false) {
 $('localStatus').textContent=label;
 banner('browserState',bannerText,active);
}

function toggleLocal() {
 if (!$('localEnabled').checked) {
  window.meshLocal?.stop();
  localStatus('Off','Off');
  return;
 }
 localStatus('Exact processing enabled. Load MiniLM for semantic tasks.','Exact processing');
}

async function loadMiniLM() {
 if (!token) return;
 if (!window.meshLocal) {
  localStatus('Browser model client is unavailable.','Unavailable');
  return;
 }
 const current=session;
 $('localEnabled').checked=true;
 $('localLoad').disabled=true;
 localStatus('Loading pinned MiniLM on this device…','Loading MiniLM',true);
 try {
  const result=await window.meshLocal.warm();
  if (current===session&&$('localEnabled').checked) {
   localStatus(result.reused?'MiniLM ready · already in memory':'MiniLM ready · '+(result.ms/1000).toFixed(2)+' s load','MiniLM ready');
   feed(result.reused?'Browser MiniLM reused':'Browser MiniLM loaded','browser','tools');
  }
 } catch {
  if (current===session&&$('localEnabled').checked) localStatus('MiniLM unavailable. Remote fallback is available.','Model unavailable');
 } finally {
  if (current===session) $('localLoad').disabled=false;
 }
}

function format(answer) {
 if (answer.error) return answer.error;
 const value=answer.output;
 if (typeof value==='string') return value;
 if (Array.isArray(value)) return value[0]?.generated_text??value[0]?.translation_text??JSON.stringify(value,null,2);
 if (value?.answer) return value.answer+(Number.isFinite(value.score)?' (confidence '+Math.round(value.score*100)+'%)':'');
 return JSON.stringify(value??null,null,2);
}

function resultState(answer) {
 if (answer.error) return {status:'Model error',progress:'Execution failed'};
 if (answer.origin==='evidence-fallback') return {status:'Evidence fallback',progress:'Available evidence could not verify the answer'};
 if (answer.completion?.status==='partial') return {status:'Partial answer',progress:'Some requested parts remain unresolved'};
 if (answer.quality?.length) return {status:'Answer rejected',progress:'Quality gate rejected the answer'};
 if (answer.origin==='document-quote') return {status:'Complete · cited',progress:'Quoted from the supplied document'};
 if (answer.execution?.recovered) return {status:'Complete · recovered',progress:`${answer.execution.recovered} specialist contributions recovered`};
 if (answer.origin==='analytical-cortex'||answer.origin==='assisted-cortex') return {status:'Complete · assisted',progress:`${answer.execution?.accepted??0} specialist contributions accepted`};
 if (answer.origin==='independent-cortex'&&answer.execution?.policy!=='direct'&&answer.execution?.assigned) return {status:'Complete · fallback',progress:'Independent answer delivered'};
 return {status:answer.origin==='independent-cortex'?'Complete · independent':'Complete',progress:'Result ready'};
}

function setRunLink(element, href) {
 if (typeof href!=='string'||!/^https:\/\/github\.com\/SouthPaw302\/NeuralMesh\/actions\/runs\/\d+\/?$/.test(href)) return;
 element.href=href;
 element.hidden=false;
}

function traceAnswer(answer,run) {
 $('lastRole').textContent=answer.role??'error';
 $('lastTime').textContent=Number.isFinite(answer.inferenceMs)?(answer.inferenceMs/1000).toFixed(2)+' s':'—';
 $('lastRun').textContent=String(run??'—');
 $('trace').textContent=JSON.stringify({
  request:answer.id,run,commit:answer.commit,role:answer.role,origin:answer.origin,learnedRoute:answer.route,
  models:answer.trace,inferenceMs:answer.inferenceMs,qualification:answer.qualification,plan:answer.plan,
  operations:answer.operations,cortexAttempts:answer.cortexAttempts,quality:answer.quality,
  completion:answer.completion,learning:answer.learning,recalled:answer.recalled,cognition:answer.cognition,execution:answer.execution,browserRouting:answer.browserRouting
 },null,2);
}

function localResult(answer,message,elapsed) {
 lastQuestion=message;
 renderMemory();
 traceAnswer({...answer,inferenceMs:elapsed},'Local');
 $('trace').textContent=JSON.stringify({...answer,execution:'browser',inferenceMs:elapsed},null,2);
 step(3);
 add('assistant',format(answer),false,'NeuralMesh · On this device');
 status('Complete · local');
 $('progress').textContent='No inference runner dispatched.';
 feed('Browser task completed','browser','activity');
 queueLocalExperience(answer,message);
}

function finishChat(answer,run,journal,message,keptPreview=false) {
 journalStatus(answer.diagnosticOnly?'History view':journal==='queued-for-drive'?'Remote experience queued for Drive · not yet committed':journal==='disabled'?'Automatic journaling off':'Remote journal unavailable or unconfirmed');
 if (answer.brainGraph) {
  window.meshGraph?.load(answer.brainGraph);
  window.meshCabin?.show('brain',false);
 }
 lastQuestion=message;
 if (answer.memoryWrite) memory=[...memory.filter(item=>item.text!==answer.memoryWrite.text),answer.memoryWrite].slice(-10);
 saveBrain();
 if (answer.learning?.candidates) $('learnStatus').textContent=JSON.stringify(answer.learning);
 traceAnswer(answer,run);
 step(3);
 const fallback=keptPreview||answer.origin==='evidence-fallback';
 add('assistant',format(answer),Boolean(answer.diagnosticOnly||answer.error||answer.quality?.length),fallback?'NeuralMesh · Fallback used':'NeuralMesh · Cloud');
 const state=resultState(answer);
 status(state.status);
 $('progress').textContent=state.progress;
 feed('Chat · '+state.status,answer.error||answer.quality?.length?'warning':'mesh','activity');
}

function readable(state) {
 return {submitted:'Submitted','awaiting-run':'Waiting for GitHub',queued:'Queued',waiting:'Waiting',pending:'Pending',
  in_progress:'Running','result-pending':'Saving result',completed:'Worker finished'}[state]??String(state);
}

async function trackRemoteAnswer(id,current,{progress,previewReady=()=>{},runFound=()=>{},job}={}) {
 let runId=job?.runId,preview,previous;
 const until=(job?.started??Date.now())+30*60*1000;
 while (Date.now()<until) {
  await delay(8000);
  if (current!==session) return null;
  const query=new URLSearchParams({id,activity:'1'});
  if (runId) query.set('runId',runId);
  if (preview) query.set('skipPreview','1');
  let result;
  try {result=await api('?'+query);}
  catch (error) {
   if (current===session) progress('Polling failed; retrying: '+error.message, true);
   continue;
  }
  if (current!==session) return null;
  runId=result.runId??runId;
  if (runId) runFound(runId);
  setRunLink($('runLink'),result.url);
  if (result.status!==previous&&inProgress.has(result.status)) feed('Task · '+readable(result.status),'mesh','activity');
  previous=result.status;
  const active=result.activity;
  const detail=active?` · ${active.running} running, ${active.finished} finished${active.retryJobs?`, ${active.retryJobs} retry jobs`:''}`:'';
  progress((preview?'Independent answer ready · waiting for review':readable(result.status))+detail,inProgress.has(result.status),result.status);
  if (result.preview&&!preview) {
   preview=result.preview;
   previewReady(preview);
  }
  if (result.answer) return {answer:result.answer,runId,journal:result.journalStatus};
  if (result.error) {
   if (!preview) throw Object.assign(Error(result.error),{terminal:true});
   break;
  }
 }
 if (!preview) throw Error('Polling timed out. Open the GitHub run to check the request.');
 return {answer:preview,runId,journal:'unavailable',keptPreview:true};
}

async function trackChat(job,current,message='') {
 let previewLine;
 $('trace').textContent='Request '+job.id;
 showJob('Cloud running','Waiting for GitHub to report progress.');
 const result=await trackRemoteAnswer(job.id,current,{
  job,
  runFound(runId) {
   if (job.runId!==runId) {job.runId=runId;pendingJob(job);}
  },
  progress(text,active,raw) {
   status(text,active);
   $('progress').textContent=text;
   showJob(text);
   if (['queued','waiting','pending'].includes(raw)) step(1);
   if (raw==='in_progress') step(2);
  },
  previewReady(answer) {
   previewLine=line('assistant',format(answer),'NeuralMesh · independent preview');
   $('progress').textContent='Independent answer ready · waiting for review';
  }
 });
 if (!result||current!==session) return;
 previewLine?.remove();
 pendingJob(null);
 finishChat(result.answer,result.runId,result.journal,message,result.keptPreview);
 if (result.keptPreview) $('progress').textContent='Independent answer kept';
 const execution=result.answer.execution;
 const detail=execution?[
  Number.isInteger(execution.assigned)?`${execution.accepted??0} of ${execution.assigned} contributions accepted`:'',
  execution.retried?`${execution.retried} retried`:'',
  execution.recovered?`${execution.recovered} recovered`:''
 ].filter(Boolean).join(' · '):$('progress').textContent;
 showJob(result.keptPreview?'Independent answer kept':resultState(result.answer).status,detail);
}

function trackingError(error) {
 if (error.terminal) pendingJob(null);
 $('progress').textContent=error.message;
 status('Error');
 showJob('Tracking interrupted',error.message,Boolean(pendingJob()));
 feed('Chat tracking interrupted','warning','activity');
}

async function resumeJob() {
 const job=pendingJob(),current=session;
 if (!job||busy||!token) return;
 busy=true;
 syncControls();
 showJob('Resuming cloud job');
 status('Resuming cloud job',true);
 try {await trackChat(job,current);}
 catch (error) {if (current===session) trackingError(error);}
 finally {if (current===session) {busy=false;syncControls();}}
}

async function localChat(payload,current) {
 if (!$('localEnabled').checked||!window.meshLocal) return null;
 const local=window.meshLocal.localAnswer(payload);
 if (local) return local;
 if (payload.mode==='embedding'&&window.meshLocal.ready&&!payload.context&&!payload.memory.length&&!payload.feedback.length) {
  try {
   const result=await window.meshLocal.embed(payload.message);
   return {role:'embedding',output:JSON.stringify(result.vector),model:result.model,revision:result.revision,
    checkpoint:result.checkpoint,rank:result.rank,qualification:'On-device MiniLM embedding; no runner'};
  } catch {
   if (current===session) localStatus('Local embedding failed; using authenticated remote fallback.','Embedding fallback');
  }
 }
 return null;
}

async function addBrowserHint(payload) {
 if (!$('compareLocalRoute').checked||!$('localEnabled').checked||!window.meshLocal?.ready||payload.mode!=='auto'||payload.context||payload.history.length||payload.memory.length||payload.feedback.length) return;
 const suggestion=await Promise.race([window.meshLocal.route(payload.message).catch(()=>null),delay(200).then(()=>null)]);
 const role=suggestion?.rank?.[0]?.role;
 if (role&&$('localEnabled').checked) payload.browserHint={version:1,role,revision:suggestion.revision,checkpoint:suggestion.checkpoint};
}

// Chat controls expose only the existing, supported execution routes.
const executionChoice=document.createElement('select');
executionChoice.id='chatExecution';
executionChoice.setAttribute('aria-label','Chat execution environment');
for(const [value,label] of [['existing','Automatic execution'],['remote','GitHub runners'],['local','On-device only'],['hybrid','Local first / GitHub fallback']]){
 const option=document.createElement('option');option.value=value;option.textContent=label;executionChoice.append(option);
}
$('mode').after(executionChoice);
const modelInfo=document.createElement('small');
modelInfo.setAttribute('role','status');
modelInfo.className='notice';
const modelDetails=document.createElement('details');
const modelSummary=document.createElement('summary');
modelSummary.textContent='Advanced model and swarm options';
modelDetails.append(modelSummary,modelInfo);
const evidence=document.createElement('a');
evidence.href='https://github.com/SouthPaw302/NeuralMesh/blob/main/docs/STAGE12_COGNITIVE_EXPANSION.md';
evidence.target='_blank';evidence.rel='noopener noreferrer';evidence.textContent='Existing specialist benchmarks ↗';
modelDetails.append(document.createElement('br'),evidence);
$('contextDetails').before(modelDetails);
const modelLabels={auto:'Automatic routing / existing collective policy',generation:'Conversation — configured Cortex',translation:'Marian OPUS',sentiment:'DistilBERT SST-2',entities:'BERT NER',math:'Exact arithmetic or Qwen2.5 Math',coding:'Qwen2.5 Coder',reasoning:'DistilBERT SQuAD',embedding:'MiniLM L6 v2',knowledge:'Second Brain'};
const checkpointCatalogue={"embedding":{"repo":"Xenova/all-MiniLM-L6-v2","revision":"751bff37182d3f1213fa05d7196b954e230abad9","format":"q8","benchmark":null},"sentiment":{"repo":"Xenova/distilbert-base-uncased-finetuned-sst-2-english","revision":"0b6928efcb76139cae2c6881d49cda67fe119f42","format":"q8","benchmark":null},"entities":{"repo":"Xenova/bert-base-NER","revision":"8e892123e8b7c2c0c2bd1dcb598b7d244c4e53aa","format":"q8","benchmark":null},"generation":{"repo":"onnx-community/SmolLM2-135M-Instruct-ONNX","revision":"b8a5c0f183b78c55955a5364f610c36668b5e681","format":"q4","benchmark":null},"vision":{"repo":"Xenova/vit-base-patch16-224","revision":"66fef688e8dbe77dd9d5aa256353f9ad8b0ef799","format":"q8","benchmark":null},"math":{"repo":"onnx-community/Qwen2.5-Math-1.5B-Instruct","revision":"29b745e87b28faa666ea598ee43b4db439144be6","format":"q4","benchmark":"4/4 Stage 12 fixtures"},"coding":{"repo":"onnx-community/Qwen2.5-Coder-0.5B-Instruct","revision":"604bb1988ff789d5024d589c63cf9ae81c0c8ab5","format":"q4","benchmark":"4/4 Stage 12 fixtures"},"reasoning":{"repo":"Xenova/distilbert-base-cased-distilled-squad","revision":"bdbb0a5e9c617c3c7ea9f3cbaf2be3ad871bcd7d","format":"q8","benchmark":"4/4 Stage 12 fixtures"},"translation":{"repo":"Xenova/opus-mt-es-en","revision":"eadfd7c658a9d8929ac3b8e996b68a68e2c7d480","format":"q8","benchmark":"4/4 Stage 12 fixtures"},"audio":{"repo":"Xenova/whisper-tiny.en","revision":"79fb389fc764e7c395bd330e9531d9d32ada7049","format":"q8","benchmark":"3/4 Stage 12 fixtures"},"cortex":{"repo":"ggml-org/Qwen3.5-4B-GGUF","revision":"8d43d974efc48399cb58957ad49c8b26bf5a109c","format":"Q4_K_M","benchmark":null}};
const catalogueList=document.createElement('ul');
for(const [role,entry] of Object.entries(checkpointCatalogue)){
 const item=document.createElement('li');
 item.textContent=role+' · '+entry.repo+' · '+entry.format+' · '+entry.revision+' · '+(entry.benchmark||'See repository evidence')+(['vision','audio'].includes(role)?' · Separate runtime or internal worker; not independently selectable in hosted chat':'');
 catalogueList.append(item);
}
modelDetails.append(catalogueList);
const checkpointChoice=document.createElement('select');
checkpointChoice.setAttribute('aria-label','Conversation checkpoint');
for(const [value,label] of [['default','Configured model'],['cortex','Qwen3.5-4B Q4_K_M'],['smollm','SmolLM2-135M q4']]){
 const option=document.createElement('option');option.value=value;option.textContent=label;checkpointChoice.append(option);
}
modelDetails.append(checkpointChoice);
checkpointChoice.addEventListener('change',()=>{if(checkpointChoice.value!=='default'){$('mode').value='generation';executionChoice.value='remote';}showModelChoice();});
const collectiveChoice=document.createElement('select');
collectiveChoice.setAttribute('aria-label','Collective agent combination');
for(const [value,label] of [['auto','Automatic collective'],['generation','Generation agents'],['coding','Coding agents'],['generation,coding','Generation + coding agents']]){
 const option=document.createElement('option');option.value=value;option.textContent=label;collectiveChoice.append(option);
}
const slotChoice=document.createElement('select');
slotChoice.setAttribute('aria-label','Collective contribution slots');
for(const value of ['8','20']){const option=document.createElement('option');option.value=value;option.textContent=value+' contribution slots';slotChoice.append(option);}
modelDetails.append(collectiveChoice,slotChoice);
collectiveChoice.addEventListener('change',()=>{if(collectiveChoice.value!=='auto'){$('mode').value='auto';executionChoice.value='remote';}showModelChoice();});
function showModelChoice(){
 collectiveChoice.disabled=$('mode').value!=='auto'||executionChoice.value==='local';
 slotChoice.disabled=collectiveChoice.disabled||collectiveChoice.value==='auto';
 checkpointChoice.disabled=$('mode').value!=='generation'||executionChoice.value==='local';
 modelInfo.textContent=(modelLabels[$('mode').value]||'Configured specialist')+'. Browser inference supports MiniLM and bounded exact operations only. Collective controls select contribution slots; the scheduler groups actual runner jobs.';
}
$('mode').addEventListener('change',showModelChoice);
executionChoice.addEventListener('change',showModelChoice);
showModelChoice();

async function sendChat() {
 if (busy||!token) return;
 const message=$('prompt').value.trim();
 if (!message) return;
 const current=session, mode=$('mode').value;
 const history=messages.filter(item=>!item.diagnosticOnly).slice(-6).map(item=>({role:item.role,content:item.content.slice(0,600)}));
 const payload={message,mode,context:$('context').value,history,memory:[...memory],feedback:[...feedback],recordExperience:$('recordExperience').checked};
 if(mode==='auto'&&executionChoice.value!=='local'&&['generation','coding','generation,coding'].includes(collectiveChoice.value))payload.collective={roles:collectiveChoice.value.split(','),slots:Number(slotChoice.value)};
 if(mode==='generation'&&['cortex','smollm'].includes(checkpointChoice.value))payload.checkpoint=checkpointChoice.value;
 for (const rows of [payload.history,payload.memory,payload.feedback]) {
  while (JSON.stringify(payload).length>8500&&rows.length) rows.shift();
 }
 busy=true;
 syncControls();
 $('prompt').value='';
 add('user',message,mode==='knowledge'||/^\s*(?:second brain|knowledge|project knowledge)\s*:/i.test(message));
 clearTrace();
 status('Submitting',true);
 $('progress').textContent='Dispatching the request…';
 try {
  const execution=(payload.checkpoint||payload.collective)&&executionChoice.value!=='local'?'remote':executionChoice.value;
  if(execution==='local'||execution==='hybrid'){
   if(!$('localEnabled').checked){$('localEnabled').checked=true;toggleLocal();}
   if(payload.mode==='embedding'&&!window.meshLocal?.ready) await loadMiniLM();
  }
  if(current!==session)return;
  const start=performance.now(),local=execution==='remote'?null:await localChat(payload,current);
  if (current!==session) return;
  if (local) {localResult(local,message,performance.now()-start);return;}
  if(execution==='local')throw Object.assign(Error('This request is not supported by the embedded browser runtime; no remote request was sent.'),{terminal:true});
  if(execution!=='remote')await addBrowserHint(payload);
  if (current!==session) return;
  const job={id:crypto.randomUUID(),started:Date.now()};
  payload.clientRequestId=job.id;
  pendingJob(job);
  try {
   const task=await api('',{method:'POST',body:JSON.stringify(payload)});
   if (current!==session) return;
   job.id=task.id;
   job.runId=task.runId;
   pendingJob(job);
  } catch (error) {
   if (current!==session) return;
   if (error.status>=400&&error.status<500) throw Object.assign(error,{terminal:true});
   feed('Checking whether GitHub received the request','warning','activity');
  }
  step(0);
  feed('Chat request submitted','mesh','activity');
  await trackChat(job,current,message);
 } catch (error) {
  if (current===session) trackingError(error);
 } finally {
  if (current===session) {busy=false;syncControls();}
 }
}

async function runTool({message,mode='knowledge',destination='toolResult',label,kind='brain',graph=false,labels=[]}) {
 if (busy||!token) return;
 const current=session, target=$(destination);
 const panel=destination==='toolResult'?'tools':destination==='scienceResult'?'research':'brain';
 const payload={message,mode,context:'',history:[],memory:[],feedback:labels,recordExperience:false};
 busy=true;
 syncControls();
 $('runLink').hidden=true;
 target.hidden=false;
 target.textContent=label+' · submitting…';
 if (graph) banner('brainState','Refreshing snapshot',true);
 try {
  const task=await api('',{method:'POST',body:JSON.stringify(payload)});
  if (current!==session) return;
  $('trace').textContent='Request '+task.id;
  feed(label+' submitted',kind,panel);
  const result=await trackRemoteAnswer(task.id,current,{progress:text=>{target.textContent=label+' · '+text;}});
  if (!result||current!==session) return;
  const {answer,runId}=result;
  traceAnswer(answer,runId);
  if (answer.brainGraph&&window.meshGraph?.load(answer.brainGraph)) {
   feed('Second Brain snapshot loaded','brain','brain');
  } else {
   writeText(target,format(answer),true);
   if (graph) banner('brainState','Snapshot request unavailable');
   const failed=answer.error||answer.quality?.length||graph||answer.qualification==='Write unavailable';
   feed(label+(failed?' unavailable':' completed'),failed?'warning':kind,panel);
  }
  if (answer.learning?.candidates) $('learnStatus').textContent=JSON.stringify(answer.learning);
 } catch (error) {
  if (current===session) {
   target.textContent=error.message;
   if (graph) banner('brainState','Snapshot request failed');
   feed(label+' failed','warning',panel);
  }
 } finally {
  if (current===session) {busy=false;syncControls();}
 }
}

async function runResearch(kind='distributed-benchmark') {
 if (!token||researchBusy) return;
 const current=session;
 researchBusy=true;
 $('researchRun').disabled=true;
 $('meshPilotRun').disabled=true;
 $('researchLink').hidden=true;
 banner('researchBanner','Submitting',true);
 try {
  const task=await api('',{method:'POST',body:JSON.stringify({kind})});
  if (current!==session) return;
  feed((kind==='stage24-pilot'?'Stage 24 runner pilot':'Distributed benchmark')+' submitted','research','research');
  let runId,previous;
  for (let i=0;i<180&&current===session;i++) {
   await delay(10000);
   if (current!==session) return;
   const query=new URLSearchParams({research:task.id,kind});
   if (runId) query.set('runId',runId);
   let result;
   try {result=await api('?'+query);}
   catch (error) {if(current===session)$('researchState').textContent='Retrying status check: '+error.message;continue;}
   if (current!==session) return;
   runId=result.runId??runId;
   const text=readable(result.status)+(result.conclusion?' · '+result.conclusion:'');
   $('researchState').textContent=text;
   banner('researchBanner',text,result.status!=='completed');
   setRunLink($('researchLink'),result.url);
   if (result.status!==previous) feed('Benchmark · '+text,'research','research');
   previous=result.status;
   if (result.status==='completed') return;
  }
  if (current===session) {
   $('researchState').textContent='Status check timed out. Open the GitHub run for its current state.';
   banner('researchBanner','Status check timed out');
  }
 } catch (error) {
  if (current===session) {
   $('researchState').textContent=error.message;
   banner('researchBanner','Submission failed');
   feed('Benchmark submission failed','warning','research');
  }
 } finally {
  if (current===session) {
   researchBusy=false;
   $('researchRun').disabled=false;
 $('meshPilotRun').disabled=false;
  }
 }
}

async function searchBrain() {
 const query=$('brainQuery').value.trim(),scope=$('brainScope').value;
 if (!query||busy||!token) return;
 const project=$('brainProject').value.trim();
 if (scope==='project'&&!project) {
  const output=$('brainResults');
  output.hidden=false;
  output.textContent='Enter a project name to use this scope.';
  $('brainProject').focus();
  return;
 }
 if (scope==='project'&&/[:\r\n]/.test(project)) {
  $('brainResults').hidden=false;
  $('brainResults').textContent='Enter a project name without a colon.';
  return;
 }
 const prefix=scope==='project'?'project '+project+':':scope+':';
 // Reference is the default prefix-free scope. A general query stays scoped
 // as data when its text happens to start with a knowledge command.
 const message=scope?'Second Brain: '+prefix+' '+query:'Second Brain: '+query;
 if (!scope&&/^(?:(?:remember|correct)\b|(?:learn|graph)\s*$|(?:history|general|memory|development|wiki-history|wiki-ask|wiki)\s*:|project\s+[^:]+:)/i.test(query)) {
  $('brainResults').hidden=false;
  $('brainResults').textContent='Choose an explicit search scope to search for command-like text.';
  return;
 }
 if(scope==='wiki'&&$('localEnabled').checked&&window.meshLocal?.ready){
  const current=session,target=$('brainResults');
  busy=true;syncControls();target.hidden=false;target.textContent='Ranking approved public wiki pages on this device…';
  try{
   const result=await window.meshLocal.wiki(query);
   if(current!==session)return;
   if($('localEnabled').checked&&result.rows.length){
    writeText(target,result.output,true);
    feed('Public wiki retrieved on this device','browser','brain');
    $('trace').textContent=JSON.stringify({execution:'browser',role:'wiki',ms:result.ms,results:result.rows,keyword:result.keyword},null,2);
    return;
   }
  }catch{}finally{if(current===session){busy=false;syncControls();}}
  if(current!==session)return;
 }
 return runTool({message,destination:'brainResults',label:'Second Brain search'});
}

function form(id, handler) {
 $(id).onsubmit=event=>{event.preventDefault();return handler();};
}

$('unlock').onclick=connect;
$('loginForm').onsubmit=connect;
$('lock').onclick=lock;
// Owner-only typed verification never enters chat history, journal, public trace, or model context.
async function evidenceGateCall(body,button){
 const current=session;if(!token)return;button.disabled=true;$('evidenceGateStatus').textContent='Verifying locally…';
 try{const response=await fetch('/api/evidence',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});const result=await response.json();if(current!==session||!token)return;
  if(result.schema==='NM/ELG/SELFTEST/1')$('evidenceGateStatus').textContent=`${result.passed}/${result.total} synthetic checks passed · ${result.modelCalls} model calls · ${result.runnerDispatches} runner dispatches`;
  else if(result.schema==='NM/ELG/RESULT/1')$('evidenceGateStatus').textContent=`${result.answer} · ${result.reason} · ${result.modelCalls} model calls`;
  else $('evidenceGateStatus').textContent=typeof result.error==='string'?result.error:'Verification unavailable.';
  const out=$('evidenceGateResult');out.textContent=JSON.stringify(result,null,2);out.hidden=false;
 }catch{if(current===session&&token)$('evidenceGateStatus').textContent='Verification service unavailable.';}
 finally{if(current===session)button.disabled=false;}
}
$('evidenceGateTest')?.addEventListener('click',()=>evidenceGateCall({kind:'evidence_gate_selftest'},$('evidenceGateTest')));
$('evidenceGateForm')?.addEventListener('submit',event=>{event.preventDefault();try{const parsed=JSON.parse($('evidenceGateInput').value);if(parsed?.kind!=='typed_evidence')throw Error();evidenceGateCall(parsed,$('evidenceGateSubmit'));}catch{$('evidenceGateStatus').textContent='Enter a valid signed typed-evidence JSON request.';}});
async function runTypedRoute(body,button){
 const current=session;if(!token)return;button.disabled=true;$('routingStatus').textContent='Executing bounded local route…';
 try{
  const response=await fetch('/api/evidence',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
  const result=await response.json();if(current!==session||!token)return;
  if(result.schema==='NM/ROUTING/1'){
   $('routingStatus').textContent=result.route+' · '+result.status+' · '+result.elapsedMs+' ms · '+result.modelCalls+' model calls';
   if(body.kind!=='routing_capabilities'){
    // Private owner trace includes only bounded route metadata, never payload, claims or outputs.
    $('trace').textContent=JSON.stringify({execution:'server-local',route:result.route,status:result.status,authority:result.authority,elapsedMs:result.elapsedMs,modelCalls:result.modelCalls,runnerDispatches:result.runnerDispatches},null,2);
    feed('Typed route '+result.status,'research','research');
   }
  }else $('routingStatus').textContent=typeof result.error==='string'?result.error:'Routing unavailable.';
  $('routingResult').textContent=JSON.stringify(result,null,2);$('routingResult').hidden=false;
 }catch{if(current===session&&token)$('routingStatus').textContent='Routing service unavailable.';}
 finally{if(current===session)button.disabled=false;}
}
$('routingStatusCheck')?.addEventListener('click',()=>runTypedRoute({kind:'routing_capabilities'},$('routingStatusCheck')));
$('routingForm')?.addEventListener('submit',event=>{event.preventDefault();try{const q=JSON.parse($('routingInput').value);if(!['deterministic_task','semantic_agreement'].includes(q?.kind))throw Error();runTypedRoute(q,$('routingSubmit'));}catch{$('routingStatus').textContent='Enter a supported typed routing request.';}});
$('nexusRefresh').onclick=refreshNexus;
$('new').onclick=newChat;
$('remember').onchange=save;
$('recheckConnection').onclick=checkConnection;
$('accountsCheck').onclick=async()=>{const button=$('accountsCheck');button.disabled=true;try{await checkConnection();}finally{button.disabled=false;}};
$('accountsLock').onclick=lock;
$('retryExperience').onclick=flushExperience;
$('recordExperience').onchange=()=>{
 if (!$('recordExperience').checked) experienceOutbox.clear();
 journalStatus($('recordExperience').checked?'Drive journal enabled · queued is not yet saved':'Automatic journaling off');
};
$('keepMemory').onchange=()=>{if(!$('keepMemory').checked){memory=[];feedback=[];}saveBrain();};
$('clearMemory').onclick=()=>{memory=[];feedback=[];saveBrain();};
$('learn').onclick=labelQuestion;
$('localEnabled').onchange=toggleLocal;
$('localLoad').onclick=loadMiniLM;
$('researchRun').onclick=()=>runResearch();
$('meshPilotRun').onclick=()=>runResearch('stage24-pilot');
$('send').onclick=sendChat;
$('resumeJob').onclick=resumeJob;
$('brainGraphLoad').onclick=()=>runTool({message:'Second Brain: graph',destination:'brainGraphStatus',label:'Graph snapshot',graph:true});
$('evaluateFeedback').onclick=()=>{
 if (feedback.length) return runTool({message:'Second Brain: learn',label:'Feedback evaluation',labels:[...feedback]});
};
$('brainScope').onchange=()=>{
 const specific=$('brainScope').value==='project';
 $('brainProjectField').hidden=!specific;
 $('brainProject').required=specific;
};
form('brainSearchForm',searchBrain);
form('scienceForm',()=>runTool({
 message:'Science: '+$('sciencePlanet').value+' '+$('scienceField').value,mode:'auto',destination:'scienceResult',label:'Fact sheet lookup',kind:'research'
}));
form('brainRememberForm',()=>{
 const text=$('brainMemoryText').value.trim();
 if (text) return runTool({message:'Second Brain: remember '+$('brainMemoryKind').value+': '+text,label:'Save memory'});
});
form('brainCorrectionForm',()=>{
 const id=$('correctionId').value.trim(), text=$('correctionText').value.trim();
 if (text&&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id)) {
  return runTool({message:'Second Brain: correct '+id+': '+text,label:'Save correction'});
 }
});
window.meshCabinAsk=node=>{
 if (!node) return;
 window.meshCabin?.show('chat');
 $('mode').value='knowledge';
 $('prompt').value=(node.kind==='wiki-page'?'Second Brain: wiki-ask: ':'Second Brain: development: ')+node.title;
 $('prompt').focus();
};
window.meshCabinSources=node=>{
 if (!node) return;
 window.meshCabin?.show('brain',false);
 $('brainScope').value=node.kind==='wiki-page'?'wiki':'development';
 $('brainScope').onchange();
 $('brainQuery').value=node.title;
 $('brainQuery').focus();
 void searchBrain();
};
$('export').onclick=()=>{
 if (!token) return;
 const blob=new Blob([JSON.stringify(messages,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),link=document.createElement('a');
 link.href=url;
 link.download='neuralmesh-conversation.json';
 link.click();
 URL.revokeObjectURL(url);
};
document.querySelectorAll('[data-example]').forEach(button=>{button.onclick=()=>{
 $('prompt').value=button.dataset.example;
 $('prompt').focus();
};});
$('prompt').addEventListener('keydown',event=>{
 if (event.key==='Enter'&&!event.shiftKey&&!event.isComposing) {event.preventDefault();$('send').click();}
});

