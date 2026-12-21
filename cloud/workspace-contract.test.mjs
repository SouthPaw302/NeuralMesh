import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';
import {localAnswer} from './public/browser-policy.mjs';
class El{
 constructor(tag){this.tagName=tag;this.children=[];this.listeners={};this.style={setProperty(){}};this.dataset={};this.value='';this.hidden=false;this.disabled=false;this.textContent='';}
 append(...children){this.children.push(...children)}
 addEventListener(k,v){this.listeners[k]=v}
 setAttribute(k,v){this[k]=v}
 focus(){this.focused=true}
 click(){this.listeners.click?.({preventDefault(){}})}
 getContext(){return {clearRect(){},createLinearGradient(){return {addColorStop(){}}},fillRect(){},beginPath(){},roundRect(){},fill(){},fillText(){}}}
}
const ids=new Map(),events={};let view,downloads=[];
function el(id){if(!ids.has(id))ids.set(id,new El('div'));return ids.get(id)}
globalThis.document={getElementById:el,createElement:t=>{let x=new El(t);if(t==='a')x.click=()=>downloads.push(x);return x},addEventListener:(n,f)=>events[n]=f,querySelectorAll:()=>[]};
globalThis.window={meshCabin:{show:id=>{view=id;events['nexus:view']?.({detail:id})}}};
const {PROJECTS,pulseWav}=await import('./public/nexus-workspaces.mjs');
for(const p of PROJECTS){let r=el(p.id+'-surface');const form=r.children[1].children.find(x=>x.tagName==='form');for(const l of form.children.filter(x=>x.tagName==='label')){const f=l.children[0];ids.set(f.id,f)}}
const html=await readFile(new URL('./public/index.html',import.meta.url),'utf8');
test('8 project cards mounted',()=>assert.equal(el('projectTiles').children.length,8));
test('all project views and surfaces present',()=>{for(const p of PROJECTS){assert(html.includes('data-view="'+p.id+'"'));assert(html.includes('id="'+p.id+'-surface"'))}});
test('actual app destinations, no GitHub project tile URLs',()=>{assert.equal(PROJECTS.filter(p=>p.url).length,6);for(const p of PROJECTS.filter(p=>p.url)){assert(!p.url.includes('github.com/'));assert(p.url.startsWith('https://')||p.url==='http://127.0.0.1:8080/')}});
test('navigation invokes existing view controller',()=>{el('projectTiles').children[0].click();assert.equal(view,'godrender');assert.equal(el('ecosystemDock').hidden,false)});
test('GodRender brief handoff preserves current draft',()=>{el('prompt').value='Existing draft';el('godrender-brief').value='Copper product';el('godrender-task').value='Product';const form=el('godrender-surface').children[1].children.find(x=>x.tagName==='form');form.listeners.submit({preventDefault(){}});assert.equal(view,'chat');assert.match(el('prompt').value,/Existing draft[\s\S]*Copper product/);assert.equal(el('ecosystemDock').hidden,true)});
test('empty brief stays unsubmitted',()=>{el('godrender-brief').value=' ';view='godrender';const form=el('godrender-surface').children[1].children.find(x=>x.tagName==='form');form.listeners.submit({preventDefault(){}});assert.equal(view,'godrender')});
test('draft download filename and no dispatch',()=>{el('godrender-brief').value='Test';const form=el('godrender-surface').children[1].children.find(x=>x.tagName==='form');const btn=form.children.find(x=>x.tagName==='div').children[1];btn.click();assert.equal(downloads.at(-1).download,'godrender-brief.json')});
test('dock transfers message to same chat',()=>{el('prompt').value='';el('dockPrompt').value='Follow up';el('ecosystemDock').listeners.submit({preventDefault(){}});assert.equal(el('prompt').value,'Follow up');assert.equal(el('dockPrompt').value,'');assert.equal(view,'chat')});
test('reset clears project and dock drafts',()=>{el('godrender-brief').value=' private ';el('dockPrompt').value=' private ';events['nexus:reset']();assert.equal(el('godrender-brief').value,'');assert.equal(el('dockPrompt').value,'')});
test('actual WAV sample bytes, distinct BPM',async()=>{const x=Buffer.from(await pulseWav(120).arrayBuffer()),y=Buffer.from(await pulseWav(90).arrayBuffer());assert.equal(x.length,64044);assert.equal(x.toString('ascii',0,4),'RIFF');assert.equal(x.toString('ascii',8,12),'WAVE');assert.equal(x.readUInt32LE(24),16000);assert.equal(x.readUInt16LE(34),16);assert.notDeepEqual(x,y);assert(x.subarray(44).some(n=>n!==0))});
test('existing local arithmetic path unchanged',()=>assert.equal(localAnswer({mode:'math',message:'What is 18 times 24?',context:'',memory:[],feedback:[]}).output,'432'));
test('unknown local request never impersonates model',()=>assert.equal(localAnswer({mode:'auto',message:'Write me an essay',context:'',memory:[],feedback:[]}),null));
