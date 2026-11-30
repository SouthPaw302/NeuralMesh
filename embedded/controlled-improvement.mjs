import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {expandedLock,loadExpanded,inferExpanded,validateExpanded,expandedDigest} from './expanded-specialists.mjs';
import {wrap,unwrap,hash} from './experiential-memory.mjs';
import {selectPath} from './adaptive-connections.mjs';
const run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
const read=async f=>JSON.parse(await fs.readFile(f,'utf8'));
async function save(f,p){await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p,null,2)+'\n');}
const ids=['baseline','focus','bypass'],models={translation:expandedLock.translation,reasoning:expandedLock.reasoning};
const stop=new Set('a an the is are was were does do did what which where when who how of in on at to from for and or it its this that with'.split(' '));
const words=s=>new Set((s.toLowerCase().normalize('NFKD').replace(/\p{M}/gu,'').match(/[a-z0-9]+/g)??[]).filter(w=>!stop.has(w)));
export function focus(context,question){
 const sentences=context.match(/[^.!?]+[.!?]*/g)?.map(s=>s.trim()).filter(Boolean)??[context];
 const q=words(question),rank=sentences.map((s,i)=>({s,i,score:[...words(s)].filter(w=>q.has(w)).length})).sort((a,b)=>b.score-a.score||a.i-b.i);
 return rank.length>1&&rank[0].score>0&&rank[0].score>rank[1].score?rank[0].s:context;
}
function validCase(c){assert(c&&/^[A-Za-z0-9_-]{1,64}$/.test(c.id)&&['en','es'].includes(c.language));for(const k of ['context','question'])assert(typeof c[k]==='string'&&c[k].trim()&&c[k].length<=2000);return c;}
async function propose(){
 const policy=await read('evidence/stage14/policy.json'),p=unwrap(policy),metrics=await read('evidence/stage14/metrics.json'),cases=await read('adaptive-cases.json'),receipts=await read('evidence/stage14/receipts.json');
 assert(metrics.accepted&&metrics.policy_sha===policy.sha256);assert.equal(p.run,metrics.run);assert.equal(p.commit,metrics.commit);
 const failures=metrics.details.filter(x=>!x.correct).map(d=>{const w=receipts.test[d.id],r=unwrap(w),c=cases.find(x=>x.id===d.id);assert(c&&r.case_sha===hash(c));assert.equal(r.policy_sha,policy.sha256);assert.equal(r.run,p.run);assert.equal(r.commit,p.commit);assert.deepEqual(r.models,models);assert.equal(r.outputs[d.selected].output.answer,d.answers[d.selected]);return {id:d.id,language:d.language,selected:d.selected,answer:d.answers[d.selected],receipt_sha:w.sha256};});
 assert(failures.some(x=>x.language==='es'&&x.selected==='translated'));
 return wrap({schema:'neuralmesh-improvement-proposal-v1',parent:policy.sha256,source_metrics:hash(metrics),source_failures:failures,models,candidates:[{id:'focus',change:'unique-query-overlap-sentence',reason:'reduce distractor context in extractive QA'},{id:'bypass',change:'direct-all-languages',reason:'test cheaper route against accepted language policy'}]});
}
function contextFor(c,id,policy,translation){
 const route=id==='bypass'?'direct':selectPath(policy,c.language);
 const full=route==='translated'?translation[0].translation_text:c.context;
 return {route,context:id==='focus'?focus(full,c.question):full,calls:route==='translated'?2:1};
}
async function execute(c,policy,proposal,selected){
 validCase(c);const order=selected?['baseline',...(selected==='baseline'?[]:[selected])]:ids;
 const outputs={},pipes={},tq={specialist:'translation',text:c.context};let translation=null;
 try{
 if(order.some(id=>id!=='bypass'&&selectPath(policy,c.language)==='translated')){pipes.translation=await loadExpanded('translation');translation=await inferExpanded('translation',tq,pipes.translation);}
 pipes.reasoning=await loadExpanded('reasoning');
 for(const id of order){const x=contextFor(c,id,policy,translation),q={specialist:'reasoning',text:c.question,context:x.context};outputs[id]={...x,input_sha:expandedDigest(q),native:await inferExpanded('reasoning',q,pipes.reasoning)};}
 }finally{for(const p of Object.values(pipes))await p.dispose();}
 return wrap({schema:'neuralmesh-improvement-receipt-v1',run,commit,id:c.id,case_sha:hash(c),proposal_sha:proposal.sha256,models,order,translation,translation_sha:translation?expandedDigest(tq):null,actual_calls:order.length+Number(Boolean(translation)),outputs});
}
function check(c,w,policy,proposal,order,source){
 const p=unwrap(w);assert.equal(p.schema,'neuralmesh-improvement-receipt-v1');assert.equal(p.run,source.run);assert.equal(p.commit,source.commit);assert.equal(p.id,c.id);assert.equal(p.case_sha,hash(c));assert.equal(p.proposal_sha,proposal.sha256);assert.deepEqual(p.models,models);assert.deepEqual(p.order,order);assert.deepEqual(Object.keys(p.outputs),order);
 const needs=order.some(id=>id!=='bypass'&&selectPath(policy,c.language)==='translated'),tq={specialist:'translation',text:c.context};
 if(needs){validateExpanded('translation',tq,p.translation);assert.equal(p.translation_sha,expandedDigest(tq));}else{assert.equal(p.translation,null);assert.equal(p.translation_sha,null);}
 assert.equal(p.actual_calls,order.length+Number(needs));
 for(const id of order){const x=contextFor(c,id,policy,p.translation),o=p.outputs[id],q={specialist:'reasoning',text:c.question,context:x.context};assert.equal(o.route,x.route);assert.equal(o.context,x.context);assert.equal(o.calls,x.calls);assert.equal(o.input_sha,expandedDigest(q));validateExpanded('reasoning',q,o.native);}
 return p;
}
const norm=s=>s.toLowerCase().trim().replace(/[.!?]+$/,'').replace(/^(the|a|an)\s+/,'').replace(/\s+/g,' ');
function score(rows,truth,receipts,policy,proposal,order,source){
 const details=rows.map(c=>{const p=check(c,receipts[c.id],policy,proposal,order,source);return {id:c.id,language:c.language,actual_calls:p.actual_calls,answers:Object.fromEntries(order.map(id=>{const o=p.outputs[id];return [id,{answer:o.native.answer,correct:truth[c.id].some(a=>norm(a)===norm(o.native.answer)),chars:o.context.length,calls:o.calls}];}))};});
 const stats=Object.fromEntries(order.map(id=>{const a=details.map(d=>d.answers[id]);return [id,{correct:a.filter(x=>x.correct).length,chars:a.reduce((s,x)=>s+x.chars,0),calls:a.reduce((s,x)=>s+x.calls,0),regressions:details.filter(d=>d.answers.baseline.correct&&!d.answers[id].correct).length}];}));
 const b=stats.baseline;for(const id of order){const s=stats[id];s.eligible=id!=='baseline'&&s.correct>=9&&s.regressions===0&&s.calls<=b.calls&&(s.correct>b.correct||s.chars<=.8*b.chars);}
 return {stats,details,actual_calls:details.reduce((s,x)=>s+x.actual_calls,0)};
}
function select(sc,source,proposal,receipts){
 const eligible=ids.slice(1).filter(id=>sc.stats[id].eligible).sort((a,b)=>sc.stats[b].correct-sc.stats[a].correct||sc.stats[a].chars-sc.stats[b].chars||sc.stats[a].calls-sc.stats[b].calls||a.localeCompare(b));
 return wrap({schema:'neuralmesh-improvement-selection-v1',source,proposal_sha:proposal.sha256,selected:eligible[0]??'baseline',stats:sc.stats,details:sc.details,actual_calls:sc.actual_calls,receipts:Object.fromEntries(Object.entries(receipts).map(([id,w])=>[id,w.sha256]))});
}
function finalDecision(selection,sc,proposal,source,receipts){
 const s=unwrap(selection),promoted=s.selected!=='baseline'&&sc.stats[s.selected].eligible;
 return wrap({schema:'neuralmesh-improvement-decision-v1',source,proposal_sha:proposal.sha256,selection_sha:selection.sha256,active:promoted?s.selected:'baseline',promoted,parent:proposal.payload.parent,rollback:'baseline',stats:sc.stats,details:sc.details,actual_calls:sc.actual_calls,receipts:Object.fromEntries(Object.entries(receipts).map(([id,w])=>[id,w.sha256]))});
}
export function activePolicy(decision,expectedSha){assert.equal(decision.sha256,expectedSha);const p=unwrap(decision);assert.equal(p.schema,'neuralmesh-improvement-decision-v1');assert(ids.includes(p.active)&&p.active!=='bypass'||p.active==='bypass');assert.equal(p.rollback,'baseline');return p.active;}
export async function executePolicy(c,policy,id='baseline'){assert(ids.includes(id));const proposal=await propose();assert.equal(policy.sha256,proposal.payload.parent);const w=await execute(c,policy,proposal,id);return w.payload.outputs[id];}
async function collect(dir,rows){return Object.fromEntries(await Promise.all(rows.map(async c=>[c.id,await read(path.join(dir,c.id+'.json'))])));}
async function main(){
 const [mode,a,b]=process.argv.slice(2),policy=await read('evidence/stage14/policy.json'),proposal=await propose(),cases=await read('improvement-cases.json'),sel=cases.filter(c=>c.split==='select'),test=cases.filter(c=>c.split==='test'),source={run,commit};
 if(mode==='worker'){const c=cases.find(x=>x.id===a);assert(c);let selected=null;if(c.split==='test'){const d=await read('evidence/stage19/selection.json');assert.equal(unwrap(d).proposal_sha,proposal.sha256);selected=d.payload.selected;}const w=await execute(c,policy,proposal,selected);await save(path.join('improvement-out',c.id+'.json'),w);console.log(JSON.stringify({id:c.id,answers:Object.fromEntries(Object.entries(w.payload.outputs).map(([id,o])=>[id,o.native.answer]))}));}
 else if(mode==='select'){const r=await collect(a,sel),sc=score(sel,await read('improvement-selection-truth.json'),r,policy,proposal,ids,source),decision=select(sc,source,proposal,r);await save(path.join(b,'proposal.json'),proposal);await save(path.join(b,'selection.json'),decision);await save(path.join(b,'selection-receipts.json'),r);console.log(JSON.stringify(decision.payload));}
 else if(mode==='final'){
 const prior=await read('evidence/stage19/selection.json'),stored=await read('evidence/stage19/proposal.json'),r=await read('evidence/stage19/selection-receipts.json');assert.deepEqual(stored,proposal);
 const s=unwrap(prior),sc=score(sel,await read('improvement-selection-truth.json'),r,policy,proposal,ids,s.source);assert.deepEqual(prior,select(sc,s.source,proposal,r));assert.notEqual(s.source.run,run);
 const order=['baseline',...(s.selected==='baseline'?[]:[s.selected])],tr=await collect(a,test),ts=score(test,await read('improvement-test-truth.json'),tr,policy,proposal,order,source),decision=finalDecision(prior,ts,proposal,source,tr);
 const bad=structuredClone(decision);bad.payload.active=decision.payload.active==='baseline'?'focus':'baseline';assert.throws(()=>activePolicy(bad,decision.sha256));assert.throws(()=>activePolicy(wrap(bad.payload),decision.sha256));
 assert.equal(activePolicy(decision,decision.sha256),decision.payload.active);assert.equal(decision.payload.rollback,'baseline');assert.equal(policy.sha256,decision.payload.parent);assert.deepEqual(decision,finalDecision(prior,ts,proposal,source,tr));
 const metrics={schema:'neuralmesh-improvement-proof-v1',accepted:true,promoted:decision.payload.promoted,active:decision.payload.active,selection:s.stats,holdout:ts.stats,selection_calls:s.actual_calls,holdout_calls:ts.actual_calls,decision_sha:decision.sha256,rollback_verified:true,integrity_verified:true,workers:20,source};
 await save(path.join(b,'decision.json'),decision);await save(path.join(b,'test-receipts.json'),tr);await save(path.join(b,'metrics.json'),metrics);console.log(JSON.stringify(metrics));
 }else throw Error('unknown command');
}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)await main();
