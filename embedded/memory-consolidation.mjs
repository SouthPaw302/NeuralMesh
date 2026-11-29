import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {lock,loadModel,encode,unit} from './cognitive-router.mjs';
import {expandedLock} from './expanded-specialists.mjs';
import {validate,unwrap,wrap,hash} from './experiential-memory.mjs';
const files=['memory/expanded-state-v2.json','evidence/stage13/metrics.json','evidence/stage13/packets.json','evidence/stage13/results.json','distributed-fixtures.json','evidence/stage14/metrics.json','evidence/stage14/policy.json','evidence/stage14/receipts.json','adaptive-cases.json'];
const layers=['episodic','semantic','procedural'],run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
const read=async f=>JSON.parse(await fs.readFile(f,'utf8'));
async function save(f,p){await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p)+'\n');}
const clean=s=>String(s??'').replace(/\s+/g,' ').trim().slice(0,1600);
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const ref=(file,id,sha)=>({file,id,sha});
const v=(text,status,sources,aliases=[])=>({text:clean(text),status,sources,aliases});
function input(q){if(!q)return '';return clean([q.instruction,q.query,q.text,q.context,q.recall?'Recall '+q.recall:'',q.image?'Image input':'',q.audio?'Audio input':''].filter(Boolean).join(' '));}
function output(n){if(n.role==='generation'||n.role==='math'||n.role==='coding')return clean(n.text);return clean(n.text??n.record_id);}
async function sources(){
 const manifest={},data={};for(const f of files){const b=await fs.readFile(f);manifest[f]=crypto.createHash('sha256').update(b).digest('hex');data[f]=JSON.parse(b);}
 const m=validate(data[files[0]].memory);assert.equal(m.records.length,112);assert.equal(m.root,'9a62d478e88368cfb7b3d1a6f28994c0323fa01c335dd499f8586cd406ed6acf');
 return {manifest,data,m};
}
async function descriptors(){
 const {manifest,data,m}=await sources(),items=[],groups=new Map();let observations=0;
 function add(id,layer,role,variants){assert(variants.length&&variants.every(x=>x.text&&x.sources.length));items.push({id,layer,role,variants});}
 function semantic(alias,n,text,source){
  if(n.role==='recall')return;assert(typeof n.role==='string'&&typeof n.status==='string');assert(/^[a-f0-9]{64}$/.test(n.input_sha));observations++;
  const key=n.role+':'+n.input_sha,id='semantic:'+key;
  if(!groups.has(key))groups.set(key,{id,layer:'semantic',role:n.role,variants:new Map()});
  const g=groups.get(key),normalized=clean(text),sig=hash([n.native,n.status,normalized]);
  if(!g.variants.has(sig))g.variants.set(sig,v(normalized,n.status,[],[]));
  const entry=g.variants.get(sig);entry.sources.push(source);entry.aliases.push(alias);
 }
 for(const r of m.records){
  const c=r.content,source=ref(files[0],c.id,r.content_sha);let description=c.text,status=c.kind;
  if(c.kind==='observation'){const n=unwrap(c.packet);description=input(c.request)+' '+output(n);semantic(c.id,n,input(c.request)+' '+output(n),source);}
  if(c.kind==='recall')description='Memory recall experience: '+c.text+' retrieved '+c.rank[0].id;
  if(c.kind==='episode'||c.kind==='runtime-episode'){
   const p=unwrap(c.receipt);const clauses=p.task?.clauses??[];
   const parts=p.outputs.map((o,i)=>{const n=unwrap(o.packet),q=clauses[i];const alias=c.id+':'+i;const t=input(q)||p.goal||c.text;
    if(n.role!=='recall')semantic(alias,n,(n.role==='vision'||n.role==='audio'?output(n):t+' '+output(n)),ref(files[0],alias,o.packet.sha256));
    return t+' '+(n.role==='recall'?'Recalled '+n.record_id+' ':'')+output(n);
   });description=(p.goal??c.text)+' '+parts.join(' ; ');
  }
  add(c.id,'episodic',null,[v(description,status,[source],[c.id])]);
 }
 for(const g of groups.values())add(g.id,g.layer,g.role,[...g.variants.values()]);
 const a=data[files[1]],packets=data[files[2]],results=data[files[3]],cases=data[files[4]];
 assert(a.accepted&&a.collective===5&&packets.length===20&&results.length===5);
 const packetMap=new Map(packets.map(w=>{const p=unwrap(w);assert.equal(p.run,a.run);assert.equal(p.commit,a.commit);assert.deepEqual(p.model,expandedLock[p.role]);assert.equal(p.case_sha,hash(cases.find(c=>c.id===p.case)));return [w.sha256,p];}));assert.equal(packetMap.size,20);
 const stage13refs=[];
 for(const w of results){const p=unwrap(w),c=cases.find(x=>x.id===p.case);assert(c&&p.accepted);assert.equal(p.run,a.run);assert.equal(p.commit,a.commit);
  const ps=p.packet_hashes.map(h=>{const x=packetMap.get(h);assert(x&&x.case===p.case);return x;});assert.deepEqual(ps.map(x=>x.role),['translation','reasoning','math','coding']);assert.deepEqual(ps[1].dependencies,[p.packet_hashes[0]]);assert.deepEqual(ps[2].dependencies,[p.packet_hashes[1]]);assert.deepEqual(ps[3].dependencies,[p.packet_hashes[1]]);assert.equal(p.answer,p.extracted[0]*p.extracted[1]-p.extracted[2]);assert.equal(p.answer,p.math);assert.equal(p.answer,p.code);
  const s=ref(files[3],p.case,w.sha256);stage13refs.push(s);add('stage13:'+p.case,'episodic',null,[v('Collective inventory arithmetic: '+p.translation+' '+c.operation+' Verified answer '+p.answer+'. Isolated answer '+p.baseline,'benchmark-verified',[s,...p.packet_hashes.map(h=>ref(files[2],p.case,h))])]);
 }
 const b=data[files[5]],policyW=data[files[6]],policy=unwrap(policyW),receipts=data[files[7]],acases=data[files[8]];
 assert(b.accepted&&b.policy_sha===policyW.sha256);assert.equal(b.run,policy.run);assert.equal(b.commit,policy.commit);
 assert.equal(Object.keys(receipts.training).length,10);assert.equal(Object.keys(receipts.test).length,10);
 const checkAdaptive=(w,id,split)=>{const p=unwrap(w),c=acases.find(x=>x.id===id);assert(c&&p.id===id&&c.split===split);assert.equal(p.case_sha,hash(c));assert.equal(p.run,b.run);assert.equal(p.commit,b.commit);assert.deepEqual(p.models,policy.models);assert.equal(p.policy_sha,split==='train'?null:policyW.sha256);return p;};
 assert.deepEqual(Object.entries(receipts.training).sort(([x],[y])=>x.localeCompare(y)).map(([id,w])=>{checkAdaptive(w,id,'train');return w.sha256;}),policy.training_receipts);
 for(const d of b.details){const w=receipts.test[d.id],p=checkAdaptive(w,d.id,'test'),c=acases.find(x=>x.id===d.id);assert.equal(p.selected,d.selected);assert.equal(p.selected,policy.routes[p.language]);assert.equal(p.outputs[p.selected].output.answer,d.answers[p.selected]);
 add('stage14:'+d.id,'episodic',null,[v('Adaptive '+p.language+' question answering '+c.context+' '+c.question+' Selected answer '+d.answers[p.selected]+'. Outcome '+(d.correct?'correct':'failed'),'benchmark-'+(d.correct?'verified':'failed'),[ref(files[7],d.id,w.sha256),ref(files[5],d.id,hash(d)),ref(files[6],'policy',policyW.sha256)])]);}
 const policyRef=ref(files[6],'policy',policyW.sha256),metricRef=ref(files[5],'metrics',hash(b));
 const graphRef=ref(files[1],'metrics',hash(a));
 const procedures=[
 ['procedure:inventory','Cross-lingual Spanish inventory arithmetic: translate the source to English, extract three ordered quantities, independently solve multiplication followed by subtraction using math and code specialists, require agreement with source arithmetic.',[graphRef,...stage13refs]],
 ['procedure:arithmetic-verification','Arithmetic verification procedure: reject tampered packet hashes and validly rehashed incorrect numerical results; evaluate only bounded integer arithmetic grammar, require math and code agreement with original source quantities. Never execute generated code.',[graphRef,...stage13refs]],
 ['procedure:english-qa','For an English language document and English answer, use direct extractive question answering without translation. Learned direct reliability '+policy.stats.en.direct.weight+'; bounded language-conditioned policy.',[policyRef,metricRef]],
 ['procedure:spanish-qa','For a Spanish language document requiring an English answer, translate Spanish into English before extractive question answering. Learned translated reliability '+policy.stats.es.translated.weight+'; errors remain possible.',[policyRef,metricRef]]
 ];
 for(const [id,text,refs] of procedures)add(id,'procedural',null,[v(text,'bounded-benchmark-procedure',refs)]);
 items.sort((x,y)=>x.id.localeCompare(y.id));assert.equal(new Set(items.map(x=>x.id)).size,items.length);
 return {schema:'neuralmesh-consolidated-catalog-v1',source_manifest:manifest,source_root:m.root,original_records:m.records.length,imported_experiences:15,observation_links:observations,encoder:lock.embedding,items};
}
export async function build(){const p=await descriptors(),pipe=await loadModel('embedding');try{for(const item of p.items)for(const x of item.variants)x.vector=await encode(pipe,x.text);}finally{await pipe.dispose();}return wrap(p);}
export async function verify(w){const p=unwrap(w),expected=await descriptors(),actual=structuredClone(p);for(const item of actual.items)for(const x of item.variants){assert(unit(x.vector));delete x.vector;}assert.deepEqual(actual,expected);
 assert.equal(p.items.filter(x=>x.layer==='episodic').length,127);assert.equal(p.items.filter(x=>x.layer==='procedural').length,4);
 assert.equal(p.items.filter(x=>x.layer==='semantic').flatMap(x=>x.variants).reduce((s,x)=>s+x.aliases.length,0),p.observation_links);
 return p;}
export function search(w,vector,scope={},k=3){const p=unwrap(w);assert(unit(vector));assert(Number.isInteger(k)&&k>=1&&k<=100);assert(!scope.layer||layers.includes(scope.layer));if(scope.role)assert(scope.layer==='semantic');
 const items=p.items.filter(x=>(!scope.layer||scope.layer===x.layer)&&(!scope.role||scope.role===x.role));let comparisons=0;
 const hits=items.map(x=>{const scores=x.variants.map(y=>{comparisons++;return dot(y.vector,vector);});const at=scores.indexOf(Math.max(...scores));return {id:x.id,score:scores[at],variant:at};}).sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id));
 return {comparisons,hits:hits.slice(0,k)};}
function hitTarget(p,hit,target){const x=p.items.find(i=>i.id===hit.id);return x.id===target||x.variants.some(v=>v.aliases.includes(target));}
async function main(){const [mode,a,b,c]=process.argv.slice(2);
 if(mode==='build'){const w=await build(),p=await verify(w);await save(a,w);console.log(JSON.stringify({catalog_sha:w.sha256,records:p.original_records,observations:p.observation_links,counts:Object.fromEntries(layers.map(l=>[l,p.items.filter(x=>x.layer===l).length])),variants:p.items.reduce((s,x)=>s+x.variants.length,0)}));}
 else if(mode==='query'){const w=await read(a),p=await verify(w),qs=await read('consolidation-queries.json'),q=qs.find(x=>x.id===b);assert(q);const model=await loadModel('embedding');let vector;try{vector=await encode(model,q.text);}finally{await model.dispose();}
 const scoped=search(w,vector,{layer:q.layer,role:q.role}),flat=search(w,vector);const receipt=wrap({schema:'neuralmesh-consolidation-query-v1',run,commit,query:q,catalog_sha:w.sha256,vector,scoped,flat});await save(c,receipt);console.log(JSON.stringify({id:q.id,scoped,flat}));}
 else if(mode==='evaluate'){const w=await read(a),p=await verify(w),qs=await read('consolidation-queries.json'),truth=await read('consolidation-truth.json'),details=[];assert.equal(qs.length,20);
 for(const q of qs){const receipt=await read(path.join(b,q.id+'.json')),r=unwrap(receipt);assert.equal(r.run,run);assert.equal(r.commit,commit);assert.equal(r.catalog_sha,w.sha256);assert.deepEqual(r.query,q);assert.deepEqual(r.scoped,search(w,r.vector,{layer:q.layer,role:q.role}));assert.deepEqual(r.flat,search(w,r.vector));
 assert(p.items.some(x=>hitTarget(p,{id:x.id},truth[q.id])),'missing target '+q.id);
 const rankOf=hits=>{const i=hits.findIndex(x=>hitTarget(p,x,truth[q.id]));return i<0?null:i+1;};
 details.push({id:q.id,layer:q.layer,role:q.role,target:truth[q.id],scoped:rankOf(r.scoped.hits),flat:rankOf(r.flat.hits),scoped_comparisons:r.scoped.comparisons,flat_comparisons:r.flat.comparisons});}
 const hits=(f)=>details.filter(x=>x[f]!==null).length,top1=f=>details.filter(x=>x[f]===1).length,counts=Object.fromEntries(layers.map(l=>[l,details.filter(x=>x.layer===l&&x.scoped!==null).length]));
 const scoped=details.reduce((s,x)=>s+x.scoped_comparisons,0),flat=details.reduce((s,x)=>s+x.flat_comparisons,0);
 const tamper=structuredClone(w);tamper.payload.items[0].variants[0].text+=' forged';await assert.rejects(()=>verify(tamper));await assert.rejects(()=>verify(wrap(tamper.payload)));
 const gates={accuracy:hits('scoped')>=16,layer_coverage:counts.episodic>=4&&counts.semantic>=8&&counts.procedural>=3,noninferiority:hits('scoped')>=hits('flat'),fewer_comparisons:scoped<flat,integrity:true};
 const m={schema:'neuralmesh-consolidation-proof-v1',accepted:Object.values(gates).every(Boolean),run,commit,catalog_sha:w.sha256,source_root:p.source_root,original_records:p.original_records,imported_experiences:p.imported_experiences,observation_links:p.observation_links,counts:Object.fromEntries(layers.map(l=>[l,p.items.filter(x=>x.layer===l).length])),variants:p.items.reduce((s,x)=>s+x.variants.length,0),top1:{scoped:top1('scoped'),flat:top1('flat')},top3:{scoped:hits('scoped'),flat:hits('flat')},layer_top3:counts,comparisons:{scoped,flat},gates,details};await save(c,m);console.log(JSON.stringify(m));}
 else if(mode==='verify'){const w=await read(a),p=await verify(w);console.log(JSON.stringify({verified:true,catalog_sha:w.sha256,items:p.items.length,original_records:p.original_records}));}
 else throw Error('unknown mode');}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)await main();
