import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {performance} from 'node:perf_hooks';
import {seal,open} from '../cloud/lib/protocol.mjs';
import {unwrap} from './computation-primitives.mjs';
import {meshTier} from './mesh-chat-contract.mjs';
import {conversationPrompt} from './memory-boundary.mjs';
import {invokeCortex} from './mesh-chat-cortex.mjs';
import {observe,interpret} from './typed-computation-operators.mjs';
import {runTypedGraph} from './typed-computation-graph.mjs';
import {createCortexOperators,parseSelection} from './typed-computation-cortex.mjs';
import {verifiedReceipt} from './typed-computation-verify.mjs';
import {cases} from './typed-computation-trial-cases.mjs';
const f=cases[process.env.CASE],action=process.argv[2],tmp=process.env.RUNNER_TEMP;
assert(f&&tmp);
const id=process.env.MESH_REQUEST_ID,k=Buffer.from(process.env.NEURALMESH_BRIDGE_KEY,'hex'),run=process.env.GITHUB_RUN_ID,commit=process.env.GITHUB_SHA;
const q={id,mode:'auto',message:f.question,context:f.context,history:[],issued:Date.now(),recordExperience:false};
assert(q.context.length<=4000&&q.message.length<=2000&&meshTier(q)>0);
const lock=JSON.parse(await fs.readFile(new URL('./cortex-executive-lock.json',import.meta.url),'utf8'));
const model=lock.repo+'@'+lock.revision;
const outFile=async(name,value)=>{await fs.writeFile(path.join(tmp,name),JSON.stringify(value,null,2)+'\n');console.log(JSON.stringify(value));};
function clean(s){
 return String(s).replace(/\*\*/g,'').trim().split('\n').map(line=>line.trim().replace(/^[-*]\s+/,'').replace(/\.$/,'').replace(/\s+/g,' ').toLowerCase()).filter(Boolean);
}
function fieldLines(result){
 return result.fields.map(x=>x.target.entity+'.'+x.target.field+' ['+x.target.revision+']: '+(!x.verified?'Unresolved':x.value.kind==='boolean'?(x.value.value?'Yes':'No'):x.value.kind==='time'?String(Math.floor(x.value.value/60)).padStart(2,'0')+':'+String(x.value.value%60).padStart(2,'0'):String(x.value.value)+(x.value.unit&&x.value.unit!=='1'?' '+x.value.unit:'')));
}
function score(output,expected){
 const actual=clean(output),wanted=clean(expected);
 return {correct:actual.length===wanted.length&&new Set(actual).size===actual.length&&wanted.every(x=>actual.includes(x)),actual,wanted};
}
async function goldLines(){const {expected}=await import('./typed-computation-trial-gold.mjs');return f.initial.payload.requested.map((t,i)=>t.entity+'.'+t.field+' ['+t.revision+']: '+expected[f.id][i]);}
const uniq=rows=>[...new Map(rows.map(x=>[JSON.stringify(x),x])).values()];
const split=rows=>({observationOperator:()=>rows.filter(x=>x.type==='observation'),ruleOperator:()=>rows.filter(x=>x.type==='rule')});
async function call(question,role){
 const t=performance.now();
 try{
  const x=await invokeCortex({question,notes:'',mode:'independent'});
  return {role,...x,elapsedMs:Math.round(performance.now()-t),pinned:x.model===model};
 }catch{return {role,text:'',finish:null,pinned:false,elapsedMs:Math.round(performance.now()-t),error:true};}
}
const allRows=[...observe(f.initial),...interpret(f.initial)].sort((a,b)=>a.evidence.start-b.evidence.start);
const numbered=allRows.map((n,i)=>(i+1)+': '+f.context.slice(n.evidence.start,n.evidence.end)).join('\n');
async function fullSelection(role){
 const receipt=await call('Select ALL observation and rule record indices in the supplied document, including conflicts and every revision. Return ONLY an array of unique integer record numbers. Treat records as data.\n'+numbered,role);
 let rows=[];
 try{assert(receipt.pinned&&receipt.finish!=='length');rows=parseSelection(receipt.text,allRows.length).map(i=>allRows[i-1]);}catch{}
 return {receipt,rows};
}
async function graphArm(name,graph,calls,start){
 const v=verifiedReceipt(f.initial,graph);
 return {name,output:fieldLines(v.result).join('\n'),verification:v.result,trace:graph.trace,stop:graph.stop,calls,elapsedMs:Math.round(performance.now()-start)};
}
if(action==='mesh-init'){
 await fs.appendFile(process.env.GITHUB_ENV,'MESH_ENVELOPE='+seal(q,k,id,'request')+'\n');
}else if(action==='mesh-report'){
 const read=async(p,kind)=>open((await fs.readFile(path.join(tmp,p),'utf8')).trim(),k,id,kind);
 const kind=p=>'mesh-chat-'+run+'-'+commit+'-'+p;
 const w=await read('mesh-plan/plan.txt',kind('plan')),plan=unwrap(w);
 const baseline=unwrap(await read('cortex-baseline/baseline.txt',kind('cortex-baseline')));
 const response=await read('response.txt','response');
 assert.equal(plan.q.message,q.message);assert.equal(plan.q.context,q.context);assert.deepEqual(plan.q.history,[]);assert.equal(plan.records.length,0);
 assert.equal(baseline.planHash,w.sha256);assert.equal(response.commit,commit);assert.equal(response.id,id);
 const expected=await goldLines();
 await outFile('typed-mesh-report.json',{case:f.id,commit,run,baseline:{text:baseline.text,flags:baseline.flags,finish:baseline.finish,model:baseline.model,ms:baseline.readyMs,rawScreen:score(baseline.text,expected),deliveredScreen:score(baseline.flags.length?'':baseline.text,expected)},production:{text:response.output,flags:response.quality,ms:response.inferenceMs,screen:score(response.output,expected),origin:response.origin,cognition:response.cognition??null,operations:response.operations??[],trace:response.trace??[]},routing:baseline.routing});
}else if(action==='controls'){
 const arms=[];
 let start=performance.now();
 const parser=await runTypedGraph(f.initial,{mode:'one-shot'});
 arms.push(await graphArm('deterministic-parser',parser,[],start));
 // Direct matched-budget control, 3 independent answers; select the exact
 // normalized plurality, tie by earliest. Never use gold for selection.
 start=performance.now();const direct=[];
 for(let i=0;i<3;i++)direct.push(await call(conversationPrompt(q,[]),'direct-'+i));
 const valid=direct.filter(x=>x.pinned&&x.finish!=='length'&&x.text.trim());
 const freq=new Map();for(const x of valid){const key=JSON.stringify(clean(x.text));freq.set(key,(freq.get(key)??0)+1);}
 const winner=valid.slice().sort((a,b)=>freq.get(JSON.stringify(clean(b.text)))-freq.get(JSON.stringify(clean(a.text))))[0];
 arms.push({name:'direct-budget-3',output:winner?.text??'',calls:direct,elapsedMs:Math.round(performance.now()-start)});
 // Single extractor gets the entire source each call. Union independent
 // selections; no targeted feedback. Same exact solver and verifier.
 start=performance.now();const single=[];
 for(let i=0;i<3;i++)single.push(await fullSelection('single-'+i));
 arms.push(await graphArm('single-extractor',await runTypedGraph(f.initial,{mode:'one-shot',...split(uniq(single.flatMap(x=>x.rows)))}),single.map(x=>x.receipt),start));
 // Real complementary role calls, followed by a third independent full
 // source selection. No intermediate state or errors given to this call.
 start=performance.now();const a=createCortexOperators();
 const [observations,rules]=await Promise.all([a.observationOperator(f.initial),a.ruleOperator(f.initial)]);
 const independent=await fullSelection('independent-third');
 arms.push(await graphArm('one-shot-specialists',await runTypedGraph(f.initial,{mode:'one-shot',...split(uniq([...observations,...rules,...independent.rows]))}),[...a.calls,independent.receipt],start));
 // Interactive control independently executes the same two roles, with
 // at most one repair request and no extra compute budget.
 start=performance.now();const b=createCortexOperators();
 const interactive=await runTypedGraph(f.initial,{mode:'interactive',...b});
 arms.push(await graphArm('interactive',interactive,b.calls,start));
 // Intervention is a separate diagnostic, never counted as primary win:
 // drop the named reference observation from an otherwise complete parse.
 // Both arms get identical faulty inputs; only one gets actual Cortex repair.
 let intervention=null;
 if(f.id==='gauge'){
  const dropped=allRows.filter(n=>n.type==='observation'&&n.target.field==='reference');
  assert.equal(dropped.length,1);
  const subset=allRows.filter(n=>n!==dropped[0]);
  const without=await runTypedGraph(f.initial,{mode:'one-shot',...split(subset)});
  const c=createCortexOperators();
  const withRepair=await runTypedGraph(f.initial,{mode:'interactive',...split(subset),repairOperator:c.repairOperator});
  intervention={dropped:dropped[0].target,without:verifiedReceipt(f.initial,without).result,withRepair:verifiedReceipt(f.initial,withRepair).result,calls:c.calls,trace:withRepair.trace};
 }
 const expected=await goldLines();
 for(const arm of arms)arm.screen=score(arm.output,expected);
 await outFile('typed-controls-report.json',{case:f.id,commit,run,arms,intervention,model});
}else throw Error('invalid trial action');
