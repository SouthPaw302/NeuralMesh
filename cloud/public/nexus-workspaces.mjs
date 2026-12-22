// This UI uses verified app destinations and the existing chat. It does not
// issue runner jobs, copy credentials or pretend a draft is a production job.
const PROJECTS=[
 {id:'godrender',name:'GodRender',symbol:'◉',color:'#efbf8d',detail:'Image, product, voice and video production',url:'http://127.0.0.1:8080/',launch:'Open GodRender Studio',status:'Native Studio · requires your computer',tasks:['Image','Product','Voice','Video','Music'],note:'Studio handles actual generation, media review and release. Start its native runtime first.'},
 {id:'libertydj',name:'LibertyDJ',symbol:'≋',color:'#d5acdd',detail:'Decks, analysis, loops and live mixing',url:'https://www.libertasdj.com/',launch:'Open LibertyDJ',status:'Published application · connection not checked',tasks:['Prepare tracks','Mix plan','FX idea']},
 {id:'origo',name:'Origo',symbol:'∿',color:'#d7b1de',detail:'Music creation and Pulse experiments',url:'https://origogenerator.vercel.app/',launch:'Open Origo Generator',status:'Published application · connection not checked',tasks:['Music concept','Remix concept','Pulse feedback']},
 {id:'earth',name:'PlanetaryOverwatch',symbol:'◎',color:'#a9d4bb',detail:'Weather, climates and Earth observations',url:'https://planetaryoverwatch.netlify.app/',launch:'Open PlanetaryOverwatch',status:'Previously user-tested Netlify app · live health not checked',tasks:['Weather comparison','Climate research','Observation plan']},
 {id:'possibly',name:'PossiblyEngine',symbol:'◇',color:'#b5d8d1',detail:'Models, mathematical instruments and simulations',url:'https://possiblyengine.vercel.app/',launch:'Open PossiblyEngine',status:'Published application · connection not checked',tasks:['Explore a model','Design experiment','Compare candidates']},
 {id:'alchul',name:'Alchul',symbol:'✧',color:'#e1bd8a',detail:'Chronicles, worldbuilding and the Godot world',url:'https://southpaw302.github.io/Alchul/',launch:'Open Alchul world',status:'Published Pages destination in project README · live health not checked',tasks:['Story development','Scene research','Lore question']},
 {id:'lume',name:'Lume',symbol:'◌',color:'#c6c4e9',detail:'Local companion and evolutionary experiments',url:null,status:'Local-first · no browser app destination confirmed',tasks:['Experiment plan','Replay review','Development question'],note:'Native Lume owns its identity and memory, not NeuralMesh. Local runtime must be started separately.'}
];
const $=id=>document.getElementById(id);
function make(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function button(text,fn,cls){const b=make('button',text,cls);b.type='button';b.addEventListener('click',fn);return b}
function section(title,desc){const s=make('section',undefined,'project-section');s.append(make('h2',title));if(desc)s.append(make('p',desc));return s}
function download(name,blob){const url=URL.createObjectURL(blob);const a=make('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function draftToChat(text){
 const prompt=$('prompt');if(prompt.value.trim()&&prompt.value.trim()!==text.trim()){const next=[prompt.value,text].join('\n\n');if(next.length>2000){window.meshCabin?.show('chat');$('progress').textContent='Existing draft is too long to combine. Edit it first; your project brief stays saved in this tab.';prompt.focus();return false}prompt.value=next}else prompt.value=text;
 window.meshCabin?.show('chat');prompt.focus();return true
}
function field(form,label,element){const l=make('label',label);l.append(element);form.append(l);return element}
function renderTiles(){
 const root=$('projectTiles');
 for(const p of PROJECTS){
  const b=button('',()=>window.meshCabin?.show(p.id),'project-tile');b.style.setProperty('--project-color',p.color);
  const icon=make('span',p.symbol,'project-symbol');icon.setAttribute('aria-hidden','true');
  b.append(icon,make('strong',p.name),make('small',p.detail),make('span','Open project →','tile-action'));root.append(b);
 }
}
function renderProject(p){
 const root=$(p.id+'-surface');
 const start=section('Open your project',p.status);const actions=make('div',undefined,'project-actions');
 if(p.url){const a=make('a',p.launch+' ↗');a.href=p.url;a.target='_blank';a.rel='noopener noreferrer';actions.append(a)}
 if(p.id==='lume')actions.append(make('span','Start Lume on your authorized computer before connecting.','project-status'));

 start.append(actions);if(p.note)start.append(make('p',p.note));root.append(start);
 const work=section(p.id==='godrender'?'Prepare a production':'Prepare a task','Compose a request, then review it in Chat or download the brief. This does not run the project.');
 const form=make('form',undefined,'project-form'),select=make('select');select.id=p.id+'-task';
 for(const t of p.tasks){const opt=make('option',t);opt.value=t;select.append(opt)}
 field(form,'Task',select);const brief=make('textarea');brief.id=p.id+'-brief';brief.maxLength=1400;brief.required=true;brief.placeholder='Describe the result you want…';field(form,'Brief',brief);
 const controls=make('div',undefined,'project-actions'),send=make('button','Continue in NeuralMesh','primary');send.type='submit';
 const status=make('p','','project-status');status.setAttribute('role','status');
 const task=()=>({schema:'nexus-workspace-brief/v1',project:p.name,task:select.value,brief:brief.value.trim(),state:'draft',execution:'not-submitted'});
 form.addEventListener('submit',e=>{e.preventDefault();if(!brief.value.trim()){status.textContent='Enter a brief first.';return}draftToChat(p.name+' — '+select.value+': '+brief.value.trim()+'\nHelp plan this task. Only report actual execution if supported by a receipt.');});
 controls.append(send,button('Download brief',()=>{if(!brief.value.trim()){status.textContent='Enter a brief first.';brief.focus();return}download(p.id+'-brief.json',new Blob([JSON.stringify(task(),null,2)],{type:'application/json'}));status.textContent='Draft downloaded. No remote task submitted.'}));
 form.append(controls,status);work.append(form);root.append(work);

}
renderTiles();PROJECTS.forEach(renderProject);
for(const control of document.querySelectorAll('[data-help-prompt]'))control.addEventListener('click',()=>draftToChat(control.dataset.helpPrompt));
$('ecosystemDock').addEventListener('submit',event=>{event.preventDefault();const input=$('dockPrompt');if(input.value.trim()&&draftToChat(input.value.trim()))input.value='';});
document.addEventListener('nexus:view',event=>{$('ecosystemDock').hidden=event.detail==='chat';});
document.addEventListener('nexus:reset',()=>{for(const p of PROJECTS){$(p.id+'-brief').value='';$(p.id+'-task').selectedIndex=0}for(const status of document.querySelectorAll('.project-form [role=status]'))status.textContent='';$('dockPrompt').value='';});
export {PROJECTS,draftToChat};
