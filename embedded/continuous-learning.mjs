import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {lock,train,loadModel,encode,unit} from './cognitive-router.mjs';
import {expandedLock} from './expanded-specialists.mjs';
import {wrap,unwrap,hash} from './experiential-memory.mjs';
const old=Object.keys(lock),all=[...old,...Object.keys(expandedLock)],zero='0'.repeat(64),run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
const read=async f=>JSON.parse(await fs.readFile(f,'utf8'));
async function save(f,p){await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p)+'\n');}
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const normalized=v=>{const n=Math.sqrt(dot(v,v));assert(n>0);return v.map(x=>x/n);};
function blank(){return {schema:'neuralmesh-continual-router-v1',encoder:lock.embedding,models:{...lock,...expandedLock},stats:{},events:[],root:zero};}
function predict(s,v){assert(unit(v));return Object.entries(s.stats).map(([role,x])=>({role,score:dot(v,normalized(x.sum))})).sort((a,b)=>b.score-a.score||a.role.localeCompare(b.role))[0]?.role??null;}
function apply(s,f){
 assert(typeof f.id==='string'&&/^[A-Za-z0-9_-]{1,80}$/.test(f.id));assert(typeof f.text==='string'&&f.text.trim()&&f.text.length<=1000);assert(all.includes(f.role));assert(Number.isInteger(f.generation)&&f.generation>=0);assert(unit(f.vector));
 const existing=s.events.find(e=>e.payload.feedback.id===f.id);if(existing){assert.deepEqual(existing.payload.feedback,f,'conflicting feedback ID');return false;}
 assert(f.generation>=(s.events.at(-1)?.payload.feedback.generation??0));
 const payload={feedback:f,prior_prediction:predict(s,f.vector),previous:s.root},w=wrap(payload);
 const st=s.stats[f.role]??={count:0,sum:Array(384).fill(0)};
 st.count++;for(let i=0;i<384;i++)st.sum[i]+=f.vector[i];
 s.events.push(w);s.root=w.sha256;return true;
}
export function verify(w){const s=unwrap(w),replay=blank();for(const e of s.events){const p=unwrap(e);assert.equal(p.previous,replay.root);assert.equal(p.prior_prediction,predict(replay,p.feedback.vector));assert(apply(replay,p.feedback));assert.deepEqual(replay.events.at(-1),e);}assert.deepEqual(s,replay);return s;}
export function update(w,f){const s=structuredClone(verify(w));apply(s,f);return wrap(s);}
export function classify(w,vector){return predict(verify(w),vector);}
// Reuse accepted learned prototypes as contextual affinity, not a probability of factual correctness.
export function contextualAffinities(verifiedState,vector){assert(unit(vector));return Object.fromEntries(Object.entries(verifiedState.stats).map(([role,x])=>[role,Math.max(-1,Math.min(1,dot(vector,normalized(x.sum))))]));}
async function generation(n,prior){const s=n===0?blank():structuredClone(verify(prior)),model=await loadModel('embedding');try{
 const rows=n===0?old.flatMap(role=>train[role].map((text,i)=>({id:'seed-'+role+'-'+i,role,text,generation:0}))):(await read('continuous-feedback.json')).filter(x=>x.generation===n);
 for(const f of rows)assert(apply(s,{...f,vector:await encode(model,f.text)}));
 }finally{await model.dispose();}const w=wrap(s);verify(w);return w;}
function retentionQueries(){return read('routing-tasks.json').then(rows=>rows.flatMap(x=>x.requests).map(q=>({id:q.id,text:q.instruction})));}
function checkStages(g){const s=g.map(verify);assert.deepEqual(s.map(x=>x.events.length),[40,58,70]);assert.deepEqual(s.map(x=>Object.keys(x.stats).length),[5,8,10]);for(let i=1;i<3;i++){assert.deepEqual(s[i].events.slice(0,s[i-1].events.length),s[i-1].events);for(const r of old)assert.deepEqual(s[i].stats[r],s[0].stats[r]);}return s;}
async function main(){const [mode,a,b,c]=process.argv.slice(2);
 if(mode==='seed'){const g0=await generation(0);await save(path.join(a,'generation-0.json'),g0);const g1=await generation(1,g0);await save(path.join(a,'generation-1.json'),g1);console.log(JSON.stringify({counts:[verify(g0).events.length,verify(g1).events.length],roots:[g0.sha256,g1.sha256]}));}
 else if(mode==='advance'){const g0=await read(path.join(a,'generation-0.json')),g1=await read(path.join(a,'generation-1.json'));verify(g0);verify(g1);const g2=await generation(2,g1);checkStages([g0,g1,g2]);await save(b,g2);console.log(JSON.stringify({restored:58,appended:12,events:70,roles:10,root:g2.sha256}));}
 else if(mode==='query'){const g=[await read('evidence/stage16/generation-0.json'),await read('evidence/stage16/generation-1.json'),await read(a)],s=checkStages(g),qs=await read('continuous-queries.json'),i=qs.findIndex(q=>q.id===b);assert(i>=0);const hist=await retentionQueries(),selected=[{...qs[i],type:'fresh'},...(i<10?hist.slice(i*3,i*3+3).map(q=>({...q,type:'retention'})):[])],model=await loadModel('embedding'),results=[];
 try{for(const q of selected){const vector=await encode(model,q.text);results.push({...q,vector,predictions:s.map(x=>predict(x,vector))});}}finally{await model.dispose();}
 await save(c,wrap({schema:'neuralmesh-continual-query-v1',run,commit,worker:b,roots:g.map(x=>x.sha256),results}));console.log(JSON.stringify({worker:b,results:results.map(x=>({id:x.id,predictions:x.predictions}))}));}
 else if(mode==='evaluate'){const g=[await read('evidence/stage16/generation-0.json'),await read('evidence/stage16/generation-1.json'),await read(a)],s=checkStages(g),qs=await read('continuous-queries.json'),truth=await read('continuous-truth.json'),hist=await retentionQueries(),ht=await read('routing-truth.json'),details=[];
 for(let i=0;i<qs.length;i++){const q=qs[i],r=unwrap(await read(path.join(b,q.id+'.json')));assert.equal(r.run,run);assert.equal(r.commit,commit);assert.equal(r.worker,q.id);assert.deepEqual(r.roots,g.map(x=>x.sha256));const expected=[{...q,type:'fresh'},...(i<10?hist.slice(i*3,i*3+3).map(x=>({...x,type:'retention'})):[])];assert.equal(r.results.length,expected.length);
 for(let j=0;j<expected.length;j++){const {vector,predictions,...q2}=r.results[j];assert.deepEqual(q2,expected[j]);assert.deepEqual(predictions,s.map(x=>predict(x,vector)));const target=(q2.type==='fresh'?truth:ht)[q2.id];assert(all.includes(target));details.push({id:q2.id,type:q2.type,target,predictions});}}
 assert.equal(details.length,50);assert.equal(new Set(details.map(x=>x.id)).size,50);
 const scores=Array.from({length:3},(_,i)=>{const score=f=>details.filter(x=>f(x)&&x.predictions[i]===x.target).length;return {fresh:score(x=>x.type==='fresh'),new_roles:score(x=>x.type==='fresh'&&!old.includes(x.target)),old_roles:score(x=>x.type==='fresh'&&old.includes(x.target)),retention:score(x=>x.type==='retention')};});
 const last=scores[2],first=scores[0],mid=scores[1],feedback=s[2].events.at(-1).payload.feedback;assert.deepEqual(update(g[2],feedback),g[2]);assert.throws(()=>update(g[2],{...feedback,text:feedback.text+' conflicting'}),/conflicting feedback ID/);
 const tamper=structuredClone(g[2]);tamper.payload.stats[old[0]].sum[0]+=.1;assert.throws(()=>verify(wrap(tamper.payload)));
 const gates={new_role_accuracy:last.new_roles>=8,total:last.fresh>=18,improvement:last.new_roles>first.new_roles&&last.new_roles>mid.new_roles,old_retention:last.old_roles>=first.old_roles,historical_retention:last.retention>=first.retention,integrity:true};
 const metrics={schema:'neuralmesh-continual-proof-v1',accepted:Object.values(gates).every(Boolean),run,commit,roots:g.map(x=>x.sha256),events:s.map(x=>x.events.length),roles:s.map(x=>Object.keys(x.stats).length),scores,gates,details};await save(c,metrics);console.log(JSON.stringify(metrics));}
 else if(mode==='verify'){const g=[await read(path.join(a,'generation-0.json')),await read(path.join(a,'generation-1.json')),await read(path.join(a,'generation-2.json'))];checkStages(g);console.log(JSON.stringify({verified:true,events:70,roles:10,root:g[2].sha256}));}
 else throw Error('unknown mode');}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)await main();
