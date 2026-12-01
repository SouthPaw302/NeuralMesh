import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {expandedLock,loadExpanded,inferExpanded,validateExpanded,expandedDigest} from './expanded-specialists.mjs';
import {wrap,unwrap,hash} from './experiential-memory.mjs';
const run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
import {posteriorReliability} from './adaptive-reliability.mjs';
const paths=['direct','translated'],languages=['en','es'],cost={direct:1,translated:2};
const read=async f=>JSON.parse(await fs.readFile(f,'utf8'));
async function save(f,p){await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p,null,2)+'\n');}
function validateCase(c){assert(c&&/^[a-zA-Z0-9_-]{1,64}$/.test(c.id));assert(languages.includes(c.language));for(const k of ['context','question'])assert(typeof c[k]==='string'&&c[k].trim()&&c[k].length<=2000);return c;}
const norm=s=>s.toLowerCase().trim().replace(/[.!?]+$/,'').replace(/^(the|a|an)\s+/,'').replace(/\s+/g,' ');
const success=(answer,aliases)=>aliases.some(x=>norm(answer)===norm(x));
const score=posteriorReliability;
function best(stats){return [...paths].sort((a,b)=>(score(stats[b])-.05*cost[b])-(score(stats[a])-.05*cost[a])||cost[a]-cost[b])[0];}
function checkPolicy(w){const p=unwrap(w);assert.equal(p.schema,'neuralmesh-adaptive-policy-v1');assert.deepEqual(p.models,{reasoning:expandedLock.reasoning,translation:expandedLock.translation});for(const l of languages){for(const r of paths){const v=p.stats[l][r];assert(Number.isInteger(v.trials)&&v.trials>=0&&Number.isInteger(v.wins)&&v.wins>=0&&v.wins<=v.trials);assert.equal(v.weight,score(v));}assert.equal(p.routes[l],best(p.stats[l]));}return p;}
export function selectPath(policy,language){assert(languages.includes(language));return checkPolicy(policy).routes[language];}
async function route(c,r,models){
 const q={specialist:'translation',text:c.context};let tr=null,context=c.context;
 if(r==='translated'){if(!models.translation)models.translation=await loadExpanded('translation');tr=await inferExpanded('translation',q,models.translation);context=tr[0].translation_text;}
 if(!models.reasoning)models.reasoning=await loadExpanded('reasoning');
 const qa={specialist:'reasoning',text:c.question,context},out=await inferExpanded('reasoning',qa,models.reasoning);
 return {path:r,calls:cost[r],translation:tr,translation_digest:tr?expandedDigest(q):null,qa_digest:expandedDigest(qa),output:out};
}
function checkRoute(c,r,x){assert.equal(x.path,r);assert.equal(x.calls,cost[r]);let context=c.context;
 if(r==='translated'){const q={specialist:'translation',text:c.context};validateExpanded('translation',q,x.translation);assert.equal(x.translation_digest,expandedDigest(q));context=x.translation[0].translation_text;}else{assert.equal(x.translation,null);assert.equal(x.translation_digest,null);}
 const q={specialist:'reasoning',text:c.question,context};assert.equal(x.qa_digest,expandedDigest(q));validateExpanded('reasoning',q,x.output);
}
export async function executeSelected(c,policy){validateCase(c);const models={};try{return await route(c,selectPath(policy,c.language),models);}finally{for(const m of Object.values(models))await m.dispose();}}
async function worker(c,policy){validateCase(c);const models={},selected=policy?selectPath(policy,c.language):null,order=selected?[selected,...paths.filter(x=>x!==selected)]:paths,outputs={};
 try{for(const r of order)outputs[r]=await route(c,r,models);}finally{for(const m of Object.values(models))await m.dispose();}
 return wrap({schema:'neuralmesh-adaptive-receipt-v1',run,commit,id:c.id,case_sha:hash(c),split:c.split,language:c.language,models:{reasoning:expandedLock.reasoning,translation:expandedLock.translation},policy_sha:policy?.sha256??null,selected,order,outputs});
}
function checkReceipt(c,w,policy){const p=unwrap(w);assert.equal(p.schema,'neuralmesh-adaptive-receipt-v1');assert.equal(p.run,run);assert.equal(p.commit,commit);assert.equal(p.id,c.id);assert.equal(p.case_sha,hash(c));assert.equal(p.language,c.language);assert.equal(p.split,c.split);assert.deepEqual(p.models,{reasoning:expandedLock.reasoning,translation:expandedLock.translation});assert.equal(p.policy_sha,policy?.sha256??null);
 const selected=policy?selectPath(policy,c.language):null;assert.equal(p.selected,selected);assert.deepEqual(p.order,selected?[selected,...paths.filter(x=>x!==selected)]:paths);
 assert.deepEqual(Object.keys(p.outputs),p.order);for(const r of paths)checkRoute(c,r,p.outputs[r]);return p;
}
function train(rows,truth,receipts){const stats=Object.fromEntries(languages.map(l=>[l,Object.fromEntries(paths.map(r=>[r,{wins:0,trials:0}]))]));
 for(const c of rows){const p=checkReceipt(c,receipts[c.id],null);assert.equal(c.split,'train');assert(Array.isArray(truth[c.id]));for(const r of paths){const v=stats[c.language][r];v.trials++;v.wins+=Number(success(p.outputs[r].output.answer,truth[c.id]));}}
 for(const l of languages)for(const r of paths)stats[l][r].weight=score(stats[l][r]);
 return wrap({schema:'neuralmesh-adaptive-policy-v1',run,commit,models:{reasoning:expandedLock.reasoning,translation:expandedLock.translation},training_receipts:rows.map(c=>receipts[c.id].sha256),stats,routes:Object.fromEntries(languages.map(l=>[l,best(stats[l])]))});
}
async function loadReceipts(dir,rows){const out={};for(const c of rows)out[c.id]=await read(path.join(dir,c.id+'.json'));return out;}
async function main(){const [mode,a,b,c,d]=process.argv.slice(2),cases=await read('adaptive-cases.json'),training=cases.filter(x=>x.split==='train'),test=cases.filter(x=>x.split==='test');
 if(mode==='worker'){const row=cases.find(x=>x.id===a);assert(row);const p=row.split==='test'?await read(b):null;assert.equal(Boolean(p),row.split==='test');if(p){assert.equal(p.payload.run,run);assert.equal(p.payload.commit,commit);}const w=await worker(row,p);await save('adaptive-out/'+row.id+'.json',w);console.log(JSON.stringify({id:row.id,selected:w.payload.selected,answers:Object.fromEntries(paths.map(r=>[r,w.payload.outputs[r].output.answer]))}));}
 else if(mode==='train'){const receipts=await loadReceipts(a,training),truth=await read('adaptive-train-truth.json'),p=train(training,truth,receipts);checkPolicy(p);await save(b,p);console.log(JSON.stringify(p.payload.stats));console.log(JSON.stringify(p.payload.routes));}
 else if(mode==='evaluate'){const policy=await read(c),p=checkPolicy(policy),tr=await loadReceipts(a,training),te=await loadReceipts(b,test);assert.deepEqual(policy,train(training,await read('adaptive-train-truth.json'),tr));const truth=await read('adaptive-test-truth.json'),details=[];for(const row of test){const rec=checkReceipt(row,te[row.id],policy);const hits=Object.fromEntries(paths.map(r=>[r,success(rec.outputs[r].output.answer,truth[row.id])]));details.push({id:row.id,language:row.language,selected:rec.selected,answers:Object.fromEntries(paths.map(r=>[r,rec.outputs[r].output.answer])),hits,correct:hits[rec.selected],calls:cost[rec.selected]});}
 const selected=details.filter(x=>x.correct).length,direct=details.filter(x=>x.hits.direct).length,translated=details.filter(x=>x.hits.translated).length,calls=details.reduce((s,x)=>s+x.calls,0),weights=languages.flatMap(l=>paths.map(r=>p.stats[l][r].weight));
 const gates={different_routes:p.routes.en!==p.routes.es,accuracy:selected>=8,baseline:selected>=Math.max(direct,translated)-1,calls:calls<=15,strengthened:weights.some(x=>x>.5),weakened:weights.some(x=>x<.5)};
 const m={schema:'neuralmesh-adaptive-proof-v1',run,commit,accepted:Object.values(gates).every(Boolean),workers:20,training:10,holdout:10,selected,direct,translated,selected_calls:calls,always_direct_calls:10,always_translated_calls:20,actual_benchmark_calls:60,policy_sha:policy.sha256,gates,details};
 await save(path.join(d,'metrics.json'),m);await save(path.join(d,'policy.json'),policy);await save(path.join(d,'receipts.json'),{training:tr,test:te});console.log(JSON.stringify(m));}
 else throw Error('unknown mode');
}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)await main();
