'use strict';
const $=id=>document.getElementById(id);let token='',messages=[],busy=false,session=0,memory=[],feedback=[],lastQuestion='',researchBusy=false;
const saved='neuralmesh-stage21-history',brain='neuralmesh-stage22-memory';
const experienceOutbox=new Map();let sendingExperience=false;
function journalStatus(text){$('experienceStatus').textContent=text;$('retryExperience').disabled=!experienceOutbox.size||sendingExperience||!token;}
async function flushExperience(){
 if(!token||sendingExperience||!experienceOutbox.size)return;
 const current=session;sendingExperience=true;journalStatus('Submitting local experience journal…');
 try{
  for(const [id,body] of experienceOutbox){
   if(current!==session||!token)break;
   const response=await api('',{method:'POST',body:JSON.stringify(body),keepalive:true});
   if(current!==session)return;
   if(response.id!==id||response.status!=='queued')throw Error('Unconfirmed journal submission');
   experienceOutbox.delete(id);
  }
  if(current===session)journalStatus('Queued for Drive consolidation · not yet committed');
 }catch{if(current===session)journalStatus('Local journal not confirmed · retry available');}
 finally{sendingExperience=false;if(current===session)$('retryExperience').disabled=!experienceOutbox.size||!token;}
}
function queueLocalExperience(a,message){
 if(!$('recordExperience').checked)return;
 const id=crypto.randomUUID(),answer=a.role==='embedding'?'[Semantic embedding produced; raw vector omitted.]':String(a.output??'').slice(0,5000);
 experienceOutbox.set(id,{kind:'experience',id,occurredAt:Date.now(),message:message.slice(0,2000),answer,role:a.role});void flushExperience();
}
$('retryExperience').onclick=()=>void flushExperience();
$('recordExperience').onchange=()=>{if(!$('recordExperience').checked){experienceOutbox.clear();journalStatus('Automatic journaling off; previously accepted records are unchanged.');}else journalStatus('Drive journal enabled · queued is not yet saved');};

function renderMemory(){$('memoryCount').textContent=memory.length+' facts · '+feedback.length+' labels';$('memoryView').textContent=memory.length?memory.map(x=>x.text).join('\n\n'):'No saved facts.';$('learn').disabled=!lastQuestion;}
function saveBrain(){if($('keepMemory').checked){try{localStorage.setItem(brain,JSON.stringify({memory,feedback}));}catch{$('learnStatus').textContent='Storage unavailable';}}else{try{localStorage.removeItem(brain);}catch{}}renderMemory();}
function restoreBrain(){try{const a=JSON.parse(localStorage.getItem(brain)||'null');if(a){$('keepMemory').checked=true;memory=Array.isArray(a.memory)?a.memory.slice(-10):[];feedback=Array.isArray(a.feedback)?a.feedback.slice(-4):[];}}catch{}renderMemory();}
$('keepMemory').onchange=()=>{if(!$('keepMemory').checked){memory=[];feedback=[];}saveBrain();};$('clearMemory').onclick=()=>{memory=[];feedback=[];saveBrain();};$('learn').onclick=()=>{if(!lastQuestion||!token)return;feedback=[...feedback.filter(x=>x.text!==lastQuestion.slice(0,300)),{id:crypto.randomUUID(),text:lastQuestion.slice(0,300),role:$('feedbackRole').value}].slice(-4);saveBrain();$('learnStatus').textContent='Candidate label recorded. Evaluated on next request.';};
$('researchRun').onclick=async()=>{if(!token||researchBusy)return;researchBusy=true;$('researchRun').disabled=true;const current=session;try{const t=await api('',{method:'POST',body:JSON.stringify({kind:'distributed-benchmark'})});$('researchState').textContent='Research submitted';let runId;for(let i=0;i<180&&current===session;i++){await new Promise(r=>setTimeout(r,10000));if(current!==session)return;const query=new URLSearchParams({research:t.id});if(runId)query.set('runId',runId);const a=await api('?'+query);runId=a.runId??runId;$('researchState').textContent=a.status+(a.conclusion?' / '+a.conclusion:'');if(a.url){$('researchLink').href=a.url;$('researchLink').hidden=false;}if(a.status==='completed')return;}}catch(e){if(current===session)$('researchState').textContent=e.message;}finally{researchBusy=false;$('researchRun').disabled=false;}};
function status(t){$('state').textContent=t;$('livePhase').textContent=t;document.querySelector('.live-strip').dataset.active=String(['Submitting','submitted','awaiting-run','queued','waiting','pending','in_progress','result-pending'].includes(t));}
function line(role,content,label){const box=document.createElement('div');box.className='bubble '+(role==='assistant'?'assistant':'');const name=document.createElement('div');name.className='role';name.textContent=label??(role==='assistant'?'NeuralMesh':'You');const body=document.createElement('div');body.textContent=content;box.append(name,body);$('messages').append(box);$('messages').scrollTop=$('messages').scrollHeight;return box;}
function save(){if($('remember').checked){try{localStorage.setItem(saved,JSON.stringify(messages.slice(-40)));}catch{$('progress').textContent='Browser history storage failed';}}else{try{localStorage.removeItem(saved);}catch{}}}
function add(role,content,diagnosticOnly=false){messages.push(diagnosticOnly?{role,content,diagnosticOnly}:{role,content});line(role,content);save();}
function step(n){if(n===-1)for(const id of ['lastRole','lastTime','lastRun'])$(id).textContent='—';for(let i=0;i<4;i++)$('s'+i).classList.toggle('on',i<=n);}
async function api(path,options={}){const r=await fetch('/api/mesh'+path,{...options,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},cache:'no-store'});const j=await r.json();if(!r.ok)throw Error(j.error||'Request failed');return j;}
$('unlock').onclick=async()=>{token=$('token').value.trim();$('token').value='';$('unlock').disabled=true;try{await api('?health=1');$('login').hidden=true;$('chat').hidden=false;status('Connected · research');restoreBrain();try{const a=JSON.parse(localStorage.getItem(saved)||'[]');if(Array.isArray(a)&&a.length){$('remember').checked=true;messages=a.filter(x=>['user','assistant'].includes(x.role)&&typeof x.content==='string').slice(-40);$('messages').replaceChildren();for(const x of messages)line(x.role,x.content);}}catch{}}catch(e){token='';$('loginStatus').textContent=e.message;status('Locked');}finally{$('unlock').disabled=false;}};
$('lock').onclick=()=>{experienceOutbox.clear();journalStatus('Session locked; unsubmitted local records cleared');window.meshLocal?.stop();$('localEnabled').checked=false;$('localStatus').textContent='Local mode off';window.meshGraph?.clear();session++;token='';busy=false;$('chat').hidden=true;$('login').hidden=false;$('loginStatus').textContent='';$('send').disabled=false;$('messages').replaceChildren();messages=[];memory=[];feedback=[];lastQuestion='';renderMemory();$('prompt').value='';$('context').value='';status('Locked');};
$('new').onclick=()=>{if(busy)return;messages=[];lastQuestion='';$('context').value='';renderMemory();$('messages').replaceChildren();save();$('trace').textContent='No task submitted.';step(-1);$('runLink').hidden=true;};
$('remember').onchange=save;
$('export').onclick=()=>{if(!token)return;const blob=new Blob([JSON.stringify(messages,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='neuralmesh-conversation.json';a.click();URL.revokeObjectURL(url);};
document.querySelectorAll('[data-example]').forEach(b=>b.onclick=()=>{$('prompt').value=b.dataset.example;$('prompt').focus();});
$('localEnabled').onchange=()=>{if(!$('localEnabled').checked){window.meshLocal?.stop();$('localStatus').textContent='Local mode off';}else $('localStatus').textContent='Local exact processing enabled; load MiniLM for semantic tasks.';};
$('localLoad').onclick=async()=>{if(!token||!window.meshLocal)return;const current=session;$('localEnabled').checked=true;$('localLoad').disabled=true;$('localStatus').textContent='Loading pinned MiniLM on this device…';try{const a=await window.meshLocal.warm();if(current===session&&$('localEnabled').checked)$('localStatus').textContent='MiniLM ready · '+(a.ms/1000).toFixed(2)+' s load';}catch{if(current===session)$('localStatus').textContent='Local model unavailable; remote fallback remains available.';}finally{$('localLoad').disabled=false;}};
function localResult(a,message,ms){lastQuestion=message;renderMemory();$('lastRole').textContent=a.role;$('lastTime').textContent=(ms/1000).toFixed(2)+' s';$('lastRun').textContent='Local';step(3);add('assistant',format(a));$('trace').textContent=JSON.stringify({...a,execution:'browser',inferenceMs:ms},null,2);status('Complete · local');$('progress').textContent='No inference runner dispatched.';queueLocalExperience(a,message);}
function format(a){if(a.error)return a.error;const o=a.output;if(typeof o==='string')return o;if(Array.isArray(o)){if(o[0]?.generated_text)return o[0].generated_text;if(o[0]?.translation_text)return o[0].translation_text;return JSON.stringify(o,null,2);}if(o?.answer)return o.answer+' (confidence '+Math.round(o.score*100)+'%)';return JSON.stringify(o,null,2);}
function resultState(answer){
 if(answer.error)return {status:'Model error',progress:'Execution failed'};
 if(answer.completion?.status==='partial')return {status:'Partial answer',progress:'Some requested parts remain unresolved'};
 if(answer.quality?.length)return {status:'Answer rejected',progress:'Quality gate rejected the answer'};
 return {status:answer.origin==='independent-cortex'?'Complete · independent':'Complete',progress:'Result ready'};
}
function finishRemoteAnswer(answer,run,journal,message){
 journalStatus(answer.diagnosticOnly?'History view':journal==='queued-for-drive'?'Remote experience queued for Drive · not yet committed':journal==='disabled'?'Automatic journaling off':'Remote journal unavailable or unconfirmed');
 if(answer.brainGraph)window.meshGraph?.load(answer.brainGraph);
 lastQuestion=message;
 if(answer.memoryWrite)memory=[...memory.filter(x=>x.text!==answer.memoryWrite.text),answer.memoryWrite].slice(-10);
 saveBrain();
 if(answer.learning)$('learnStatus').textContent=JSON.stringify(answer.learning);
 $('lastRole').textContent=answer.role??'error';
 $('lastTime').textContent=Number.isFinite(answer.inferenceMs)?(answer.inferenceMs/1000).toFixed(2)+' s':'—';
 $('lastRun').textContent=String(run??'—');
 step(3);add('assistant',format(answer),Boolean(answer.diagnosticOnly||answer.error||answer.quality?.length));
 $('trace').textContent=JSON.stringify({request:answer.id,run,commit:answer.commit,role:answer.role,origin:answer.origin,learnedRoute:answer.route,models:answer.trace,inferenceMs:answer.inferenceMs,qualification:answer.qualification,plan:answer.plan,operations:answer.operations,cortexAttempts:answer.cortexAttempts,quality:answer.quality,completion:answer.completion,learning:answer.learning,recalled:answer.recalled,cognition:answer.cognition},null,2);
 const state=resultState(answer);
 status(state.status);
 $('progress').textContent=state.progress;
}
async function trackRemoteAnswer(id,current,message){
 let runId,preview,previewLine;
 const until=Date.now()+30*60*1000;
 while(Date.now()<until){
  await new Promise(resolve=>setTimeout(resolve,8000));
  if(current!==session)return;
  const query=new URLSearchParams({id});
  if(runId)query.set('runId',runId);
  if(preview)query.set('skipPreview','1');
  let result;
  try{result=await api('?'+query);}catch(e){if(current===session)$('progress').textContent='Polling failed; retrying: '+e.message;continue;}
  if(current!==session)return;
  runId=result.runId??runId;
  status(result.status);
  $('progress').textContent=preview?'Independent answer ready · waiting for review':result.status.replaceAll('-',' ');
  if(result.url){$('runLink').href=result.url;$('runLink').hidden=false;}
  if(['queued','waiting','pending'].includes(result.status))step(1);
  if(result.status==='in_progress')step(2);
  if(result.preview&&!preview){
   preview=result.preview;
   previewLine=line('assistant',format(preview),'NeuralMesh · independent answer');
   $('progress').textContent='Independent answer ready · waiting for review';
  }
  if(result.answer){
   previewLine?.remove();
   finishRemoteAnswer(result.answer,runId,result.journalStatus,message);
   return;
  }
  if(result.error&&!preview)throw Error(result.error);
  if(result.error)break;
 }
 if(!preview)throw Error('Polling timed out; inspect GitHub Actions for the request.');
 previewLine.remove();
 finishRemoteAnswer(preview,runId,'unavailable',message);
 $('progress').textContent='Independent answer kept';
}
$('send').onclick=async()=>{if(busy||!token)return;const message=$('prompt').value.trim();if(!message)return;const current=session,history=messages.filter(x=>!x.diagnosticOnly).slice(-6).map(x=>({role:x.role,content:x.content.slice(0,600)}));busy=true;$('send').disabled=true;$('prompt').value='';add('user',message,$('mode').value==='knowledge'||/^\s*(?:second brain|knowledge|project knowledge)\s*:/i.test(message));step(-1);$('runLink').hidden=true;status('Submitting');$('progress').textContent='Dispatching the research mesh…';
 try{const payload={message,mode:$('mode').value,context:$('context').value,history,memory:[...memory],feedback:[...feedback],recordExperience:$('recordExperience').checked};while(JSON.stringify(payload).length>8500&&payload.history.length)payload.history.shift();while(JSON.stringify(payload).length>8500&&payload.memory.length)payload.memory.shift();while(JSON.stringify(payload).length>8500&&payload.feedback.length)payload.feedback.shift();if($('localEnabled').checked&&window.meshLocal){
 const start=performance.now(),local=window.meshLocal.localAnswer(payload);
 if(local){localResult(local,message,performance.now()-start);return;}
 if(payload.mode==='embedding'&&window.meshLocal.ready&&!payload.context&&!payload.memory.length&&!payload.feedback.length){
  try{const a=await window.meshLocal.embed(message);if(current!==session)return;localResult({role:'embedding',output:JSON.stringify(a.vector),model:a.model,revision:a.revision,checkpoint:a.checkpoint,rank:a.rank,qualification:'On-device MiniLM embedding; no runner'},message,performance.now()-start);return;}
  catch{if(current!==session)return;$('localStatus').textContent='Local embedding failed; using authenticated remote fallback.';}
 }else if(window.meshLocal.ready&&payload.mode==='auto'){
  // A local advisory route never delays dispatch or overrides the executive.
  window.meshLocal.route(message).then(a=>{if(current===session&&$('localEnabled').checked)$('localStatus').textContent='Local route hint: '+a.rank.map(x=>x.role).join(' / ');}).catch(()=>{});
 }
}const task=await api('',{method:'POST',body:JSON.stringify(payload)});
 if(current!==session)return;
 step(0);$('trace').textContent='Request '+task.id;
 await trackRemoteAnswer(task.id,current,message);
 }
 catch(e){if(current===session){$('progress').textContent=e.message;status('Error');}}finally{if(current===session){busy=false;$('send').disabled=false;}}};
$('prompt').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('send').click();}});
