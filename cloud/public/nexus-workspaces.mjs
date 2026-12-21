// This UI uses verified app destinations and the existing chat. It does not
// issue runner jobs, copy credentials or pretend a draft is a production job.
const PROJECTS=[
 {id:'godrender',name:'GodRender',symbol:'◉',color:'#efbf8d',detail:'Image, product, voice and video production',url:'http://127.0.0.1:8080/',launch:'Open GodRender Studio',status:'Native Studio · start on your computer',tasks:['Image','Product','Voice','Video','Music'],note:'Studio handles actual generation, media review and release. Local previews below are not model inference.'},
 {id:'libertydj',name:'LibertyDJ',symbol:'≋',color:'#d5acdd',detail:'Decks, analysis, loops and live mixing',url:'https://liberty-dj.vercel.app/',launch:'Open LibertyDJ',status:'Project homepage · live health not checked',tasks:['Prepare tracks','Mix plan','FX idea']},
 {id:'origo',name:'Origo',symbol:'∿',color:'#d7b1de',detail:'Music creation and Pulse experiments',url:'https://origogenerator.vercel.app/',launch:'Open Origo Generator',status:'Repository homepage · live health not checked',tasks:['Music concept','Remix concept','Pulse feedback']},
 {id:'earth',name:'PlanetaryOverwatch',symbol:'◎',color:'#a9d4bb',detail:'Weather, climates and Earth observations',url:'https://planetaryoverwatch.netlify.app/',launch:'Open PlanetaryOverwatch',status:'Previously user-tested Netlify app · live health not checked',tasks:['Weather comparison','Climate research','Observation plan']},
 {id:'possibly',name:'PossiblyEngine',symbol:'◇',color:'#b5d8d1',detail:'Models, mathematical instruments and simulations',url:'https://possiblyengine.vercel.app/',launch:'Open PossiblyEngine',status:'Project homepage · live health not checked',tasks:['Explore a model','Design experiment','Compare candidates']},
 {id:'alchul',name:'Alchul',symbol:'✧',color:'#e1bd8a',detail:'Chronicles, worldbuilding and the Godot world',url:'https://southpaw302.github.io/Alchul/',launch:'Open Alchul world',status:'Published Pages destination in project README · live health not checked',tasks:['Story development','Scene research','Lore question']},
 {id:'lume',name:'Lume',symbol:'◌',color:'#c6c4e9',detail:'Local companion and evolutionary experiments',url:null,status:'Local-first · no browser app destination confirmed',tasks:['Experiment plan','Replay review','Development question'],note:'Native Lume owns its identity and memory, not NeuralMesh. Local runtime must be started separately.'},
 {id:'nexus',name:'Nexus Lab',symbol:'✳',color:'#a8d4a7',detail:'Model evidence, routing and specialist research',url:null,status:'Local research evidence · live gateway disabled',tasks:['Benchmark design','Training review','Federation plan'],note:'Published benchmark evidence is research-only. No automatic model promotion or live ChatGPT authorization.'}
];
const $=id=>document.getElementById(id);
function make(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function button(text,fn,cls){const b=make('button',text,cls);b.type='button';b.addEventListener('click',fn);return b}
function section(title,desc){const s=make('section',undefined,'project-section');s.append(make('h2',title));if(desc)s.append(make('p',desc));return s}
function download(name,blob){const url=URL.createObjectURL(blob);const a=make('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function draftToChat(text){
 const prompt=$('prompt');if(prompt.value.trim()&&prompt.value.trim()!==text.trim()){const next=[prompt.value,text].join('\n\n');if(next.length>2000){$('dockStatus').textContent='Existing draft is too long. Open chat to review it first.';window.meshCabin?.show('chat');return false}prompt.value=next}else prompt.value=text;
 window.meshCabin?.show('chat');prompt.focus();return true
}
function field(form,label,element){const l=make('label',label);l.append(element);form.append(l);return element}
function renderTiles(){
 const root=$('projectTiles');
 for(const p of PROJECTS){
  const b=button('',()=>window.meshCabin?.show(p.id),'project-tile');b.style.setProperty('--project-color',p.color);
  const icon=make('span',p.symbol,'project-symbol');icon.setAttribute('aria-hidden','true');
  b.append(icon,make('strong',p.name),make('small',p.detail),make('span','Open workspace →','tile-action'));root.append(b);
 }
}
function imageProof(canvas,text){
 const ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
 const gradient=ctx.createLinearGradient(0,0,w,h);gradient.addColorStop(0,'#24352b');gradient.addColorStop(1,'#101511');ctx.fillStyle=gradient;ctx.fillRect(0,0,w,h);
 ctx.fillStyle='#d6b180';ctx.beginPath();ctx.roundRect(w*.36,h*.16,w*.28,h*.60,24);ctx.fill();ctx.fillStyle='#323f36';ctx.fillRect(w*.36,h*.25,w*.28,h*.19);
 ctx.fillStyle='#ece7d9';ctx.font='bold 24px sans-serif';ctx.textAlign='center';ctx.fillText('LAYOUT PROOF',w/2,h*.38);
 ctx.fillStyle='#eee9dc';ctx.font='20px sans-serif';ctx.fillText(text.slice(0,64),w/2,h*.88,w*.92);
}
// 2-second deterministic test pulse. PCM WAV (not a trained music generator).
function pulseWav(bpm=120){
 const rate=16000,count=rate*2,buffer=new ArrayBuffer(44+count*2),v=new DataView(buffer);
 const put=(offset,s)=>[...s].forEach((c,i)=>v.setUint8(offset+i,c.charCodeAt(0)));
 put(0,'RIFF');v.setUint32(4,buffer.byteLength-8,true);put(8,'WAVE');put(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,rate,true);v.setUint32(28,rate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);put(36,'data');v.setUint32(40,count*2,true);
 for(let i=0;i<count;i++){let t=i/rate,phase=t%(60/bpm),s=Math.sin(2*Math.PI*65*phase)*Math.exp(-phase*22)*.65;v.setInt16(44+i*2,Math.round(s*32767),true)}
 return new Blob([buffer],{type:'audio/wav'})
}
function renderProject(p){
 const root=$(p.id+'-surface');
 const start=section('Open your project',p.status);const actions=make('div',undefined,'project-actions');
 if(p.url){const a=make('a',p.launch+' ↗');a.href=p.url;a.target='_blank';a.rel='noopener noreferrer';actions.append(a)}
 if(p.id==='lume')actions.append(make('span','Start Lume on your authorized computer before connecting.','project-status'));
 if(p.id==='nexus')actions.append(button('Open NeuralMesh research',()=>window.meshCabin?.show('research')));
 start.append(actions);if(p.note)start.append(make('p',p.note));root.append(start);
 const work=section(p.id==='godrender'?'Prepare a production':'Prepare a task','Compose a request, then review it in your existing NeuralMesh conversation or download the brief for the native app.');
 const form=make('form',undefined,'project-form'),select=make('select');select.id=p.id+'-task';
 for(const t of p.tasks){const opt=make('option',t);opt.value=t;select.append(opt)}
 field(form,'Task',select);const brief=make('textarea');brief.id=p.id+'-brief';brief.maxLength=1400;brief.required=true;brief.placeholder='Describe the result you want…';field(form,'Brief',brief);
 const controls=make('div',undefined,'project-actions'),send=make('button','Continue in NeuralMesh','primary');send.type='submit';
 const status=make('p','','project-status');status.setAttribute('role','status');
 const task=()=>({schema:'nexus-workspace-brief/v1',project:p.name,task:select.value,brief:brief.value.trim(),state:'draft',execution:'not-submitted'});
 form.addEventListener('submit',e=>{e.preventDefault();if(!brief.value.trim()){status.textContent='Enter a brief first.';return}draftToChat(p.name+' — '+select.value+': '+brief.value.trim()+'\nHelp plan this task. Do not claim execution without a receipt.');});
 controls.append(send,button('Download brief',()=>{if(!brief.value.trim()){status.textContent='Enter a brief first.';brief.focus();return}download(p.id+'-brief.json',new Blob([JSON.stringify(task(),null,2)],{type:'application/json'}));status.textContent='Draft downloaded. No remote task submitted.'}));
 form.append(controls,status);work.append(form);root.append(work);
 if(p.id==='godrender'){
  const preview=section('Local layout and voice previews','Quick device-only proofs. Use GodRender Studio to run trained image, video, product or voice models.');
  const canvas=make('canvas',undefined,'project-output');canvas.width=640;canvas.height=360;canvas.hidden=true;canvas.setAttribute('aria-label','Synthetic product layout proof');
  const row=make('div',undefined,'project-actions'),png=button('Download PNG',()=>canvas.toBlob(b=>{if(b)download('product-layout-proof.png',b)},'image/png'));png.disabled=true;png.dataset.previewDownload='true';
  const voice=button('Preview device voice',()=>{if(!brief.value.trim()){status.textContent='Enter text to preview first.';return}if(!('speechSynthesis' in window)||!('SpeechSynthesisUtterance' in window)){status.textContent='Device speech is unavailable.';return}window.speechSynthesis.cancel();let u=new SpeechSynthesisUtterance(brief.value.trim());u.onerror=()=>{status.textContent='Device voice unavailable or interrupted.'};window.speechSynthesis.speak(u);status.textContent='Device voice preview requested; no GodRender inference.'});
  row.append(button('Create layout proof',()=>{imageProof(canvas,brief.value.trim()||'Product concept');canvas.hidden=false;png.disabled=false;status.textContent='Local synthetic layout image generated.'}),png,voice,button('Stop voice',()=>window.speechSynthesis?.cancel()));preview.append(row,canvas);root.append(preview);
 }
 if(['libertydj','origo'].includes(p.id)){
  const pulse=section('Pulse audio fixture','Create a short deterministic kick pulse to test the handoff. This is not generated music.');
  const row=make('div',undefined,'project-actions'),tempo=make('input');tempo.type='number';tempo.min=60;tempo.max=180;tempo.value=120;tempo.setAttribute('aria-label','Tempo BPM');
  row.append(tempo,button('Download WAV',()=>{const bpm=Number(tempo.value);if(!Number.isInteger(bpm)||bpm<60||bpm>180){status.textContent='Tempo must be 60–180 BPM.';return}download('nexus-pulse-'+bpm+'bpm.wav',pulseWav(bpm));status.textContent='2-second PCM WAV fixture downloaded.'}));
  pulse.append(row);root.append(pulse);
 }
 if(p.id==='nexus'){
  const lab=section('Model qualification','I91–I100 evidence. The language scores are from saved inference, not new runs. Router and protocol scores are different tasks.');
  const table=make('table',undefined,'project-evidence');const head=make('tr');['Model','Original','Trained'].forEach(s=>head.append(make('th',s)));const th=make('thead');th.append(head);table.append(th);const tb=make('tbody');
  for(const r of [['Qwen 0.5B','1/20','11/20'],['SmolLM2 135M','0/20','3/20'],['Nexus protocol','0.7%','75.2%'],['Neural router','14/24','18/24 best']]){const tr=make('tr');r.forEach(s=>tr.append(make('td',s)));tb.append(tr)}table.append(tb);lab.append(table,make('p','24/24 deterministic task checks; new training did not beat the replay control. No promotion.'));root.append(lab);
  const auth=section('Conversation provider','Existing NeuralMesh chat remains active. ChatGPT plan sign-in is disabled pending approved authorization.');root.append(auth);
 }
}
renderTiles();PROJECTS.forEach(renderProject);
$('ecosystemDock').addEventListener('submit',event=>{event.preventDefault();const input=$('dockPrompt');if(input.value.trim()&&draftToChat(input.value.trim()))input.value='';});
document.addEventListener('nexus:view',event=>{$('ecosystemDock').hidden=event.detail==='chat';});
document.addEventListener('nexus:reset',()=>{for(const p of PROJECTS){$(p.id+'-brief').value='';$(p.id+'-task').selectedIndex=0}for(const canvas of document.querySelectorAll('.project-output')){canvas.getContext('2d').clearRect(0,0,canvas.width,canvas.height);canvas.hidden=true}for(const b of document.querySelectorAll('[data-preview-download]'))b.disabled=true;for(const status of document.querySelectorAll('.project-form [role=status]'))status.textContent='';$('dockPrompt').value='';window.speechSynthesis?.cancel()});
export {PROJECTS,pulseWav};
