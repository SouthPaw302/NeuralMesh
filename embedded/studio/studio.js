const $=id=>document.getElementById(id),roles=['embedding','sentiment','entities','generation','vision','math','coding','reasoning','translation','audio'];let token='',lastTask=null,state=null;
const titles={overview:['Cognitive network','Ten specialized models. One persistent runtime.'],tasks:['Task execution','Automatic routing and durable model results.'],memory:['Memory explorer','Episodic, semantic and procedural retrieval.'],reason:['Cooperative reasoning','Verified graph and document policy.'],resources:['Resource allocation','Budgeted scheduling and model reuse.'],learning:['Learning controls','Local supervised candidate updates.'],tools:['External tools','Explicit, audited capabilities.']};
for(const role of roles)for(const id of ['specialist','memory-role','feedback-role']){const o=document.createElement('option');o.value=role;o.textContent=role;$(id).append(o);} $('feedback-role').value='sentiment';
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('.panel').forEach(p=>p.hidden=p.id!==b.dataset.tab);$('page-title').textContent=titles[b.dataset.tab][0];$('subtitle').textContent=titles[b.dataset.tab][1];});
function note(s){$('notice').textContent=s;}function show(id,x){$(id).textContent=JSON.stringify(x,null,2);}function uid(){return 'studio-'+crypto.randomUUID();}
async function api(path,body){const r=await fetch('/api/'+path,{method:body===undefined?'GET':'POST',headers:{authorization:'Bearer '+token,'content-type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)})});const x=await r.json();if(!r.ok)throw Error(x.error??x.payload?.error??'HTTP '+r.status);return x;}
const svgNS='http://www.w3.org/2000/svg';function el(tag,attrs,text){const e=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(text)e.textContent=text;return e;}
function draw(s){const svg=$('network');svg.replaceChildren();const active=new Set(s.jobs.filter(j=>['pending','leased'].includes(j.status)).flatMap(j=>j.roles));const done=new Set(s.jobs.filter(j=>j.status==='completed').slice(0,3).flatMap(j=>j.roles));const nodes=roles.map((r,i)=>({r,x:310+190*Math.cos(-Math.PI/2+i*Math.PI/5),y:220+157*Math.sin(-Math.PI/2+i*Math.PI/5)}));for(const n of nodes)svg.append(el('line',{x1:310,y1:220,x2:n.x,y2:n.y,stroke:active.has(n.r)?'#6ce1c1':done.has(n.r)?'#80a9e8':'#334c68','stroke-width':active.has(n.r)?3:1.5}));for(const n of nodes){svg.append(el('circle',{cx:n.x,cy:n.y,r:29,fill:active.has(n.r)?'#285e55':'#20344b',stroke:done.has(n.r)?'#6ce1c1':'#496985','stroke-width':2}));svg.append(el('circle',{cx:n.x,cy:n.y,r:7,fill:'#80a9e8'}));svg.append(el('text',{x:n.x,y:n.y+43,'text-anchor':'middle',fill:'#c8d8eb','font-size':12},n.r));}svg.append(el('circle',{cx:310,cy:220,r:55,fill:'#184744',stroke:'#6ce1c1','stroke-width':2}));svg.append(el('text',{x:310,y:216,'text-anchor':'middle',fill:'#d9f7ef','font-size':16,'font-weight':700},'RUNTIME'));svg.append(el('text',{x:310,y:236,'text-anchor':'middle',fill:'#a9e0d0','font-size':11},s.busy??'IDLE'));}
async function refresh(){state=await api('status');$('connection').textContent='Connected';$('model-count').textContent=state.models.length;$('record-count').textContent=state.records;$('catalog-count').textContent=state.catalogEntries;$('event-count').textContent=state.learning.candidateEvents;$('root').textContent=state.root;$('policy').textContent=state.policy;$('busy').textContent=state.busy??'Idle';$('jobs').replaceChildren();for(const j of state.jobs){const row=document.createElement('div');row.className='job';const a=document.createElement('button'),b=document.createElement('span');
 a.type='button';a.textContent=j.roles.join(', ')+' · '+j.id;
 a.onclick=()=>{lastTask=j.id;document.querySelector('[data-tab="tasks"]').click();$('task-status').click();};
 b.textContent=j.status;row.append(a,b);$('jobs').append(row);}draw(state);}
function action(id,fn){$(id).onclick=async()=>{$(id).disabled=true;note('Running '+$(id).textContent+'…');try{await fn();await refresh();note('Operation complete.');}catch(e){note(e.message);}finally{$(id).disabled=false;}};}
action('connect',async()=>{token=$('token').value;$('token').value='';await refresh();});action('refresh',refresh);
action('submit',async()=>{
 const q={instruction:$('instruction').value},file=$('media').files[0],specialist=$('specialist').value;
 if(specialist)q.specialist=specialist;
 if(file){
  const isAudio=/\.pcm$/i.test(file.name),role=isAudio?'audio':'vision';
  if(specialist&&specialist!==role)throw Error('Choose '+role+' or automatic routing for this file.');
  if(!isAudio&&!['image/png','image/jpeg'].includes(file.type))throw Error('Choose a PNG or JPEG image.');
  if(file.size>(isAudio?960000:512000))throw Error('This file exceeds the local size limit.');
  if(isAudio&&(file.size<3200||file.size%2))throw Error('Choose raw mono 16 kHz signed PCM audio.');
  const bytes=new Uint8Array(await file.arrayBuffer());
  let raw='';
  for(let offset=0;offset<bytes.length;offset+=8192)raw+=String.fromCharCode(...bytes.subarray(offset,offset+8192));
  const base64=btoa(raw);
  if(isAudio)q.audio={encoding:'pcm_s16le',sample_rate:16000,base64};
  else q.image={mime:file.type,base64};
 }else{
  q.text=$('task-text').value;
  if($('task-context').value)q.context=$('task-context').value;
 }
 lastTask=uid();
 show('task-output',await api('tasks',{id:lastTask,clauses:[q]}));
 $('media').value='';
});
action('run',async()=>show('task-output',await api('run',{})));action('task-status',async()=>{if(!lastTask)throw Error('No task selected');show('task-output',await api('tasks/'+lastTask));});
action('search',async()=>show('memory-output',await api('memory',{query:$('memory-query').value,layer:$('memory-layer').value,role:$('memory-role').value})));
action('recall',async()=>{if(!$('memory-role').value)throw Error('Select a specialist');lastTask=uid();show('memory-output',await api('tasks',{id:lastTask,clauses:[{recall:$('memory-role').value,query:$('memory-query').value}]}));});
action('qa-run',async()=>show('qa-output',await api('qa',{language:$('language').value,context:$('qa-context').value,question:$('qa-question').value,rollback:$('rollback').checked})));
action('graph-run',async()=>show('graph-output',await api('graph',{id:uid(),source:$('graph-source').value,boxesQuestion:$('graph-a').value,question:$('graph-b').value,query:$('graph-c').value,operation:'Multiply the first quantity by the second, then subtract the third.'})));
action('plan',async()=>show('resource-output',await api('plan',{tasks:JSON.parse($('batch-input').value)})));action('batch-run',async()=>show('resource-output',await api('batch',{tasks:JSON.parse($('batch-input').value)})));
action('feedback',async()=>show('learning-output',await api('feedback',{id:uid(),text:$('feedback-text').value,role:$('feedback-role').value})));
action('discover',async()=>show('tool-output',await api('tools')));action('tool-run',async()=>show('tool-output',await api('tools',{id:uid(),tool:$('tool-name').value,args:JSON.parse($('tool-args').value)})));
setInterval(()=>{if(token)refresh().catch(()=>{});},5000);
