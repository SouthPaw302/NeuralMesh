// Dependency-driven single-runner experiment. Operators are replaceable;
// their outputs are candidates, never externally trusted final answers.
import assert from 'node:assert/strict';
import {appendNode,verifyState} from './typed-computation-state.mjs';
import {compute,key,observe,interpret,repair} from './typed-computation-operators.mjs';

const semantic=n=>JSON.stringify(n.type==='rule'?[n.operator,n.operands]:n.value);
function candidates(p,target,type){
 const all=p.nodes.filter(n=>n.type===type&&key(n.target)===key(target));
 const matched=all.filter(n=>n.binding==='record-match');
 const pool=matched.length?matched:all;
 const groups=new Map();for(const n of pool)if(!groups.has(semantic(n)))groups.set(semantic(n),n);
 return [...groups.values()];
}
function merge(state,rows,type=null,allowed=null){
 assert(Array.isArray(rows)&&rows.length<=128,'operator result bound');
 for(const row of rows){
  assert(row&&(row.type==='observation'||row.type==='rule'),'operator may only propose records or rules');
  if(type)assert.equal(row.type,type,'operator role mismatch');
  if(allowed)assert(allowed.has(key(row.target)),'unsolicited repair target');
  state=appendNode(state,row);
 }
 return state;
}
function pass(state){
 let p=verifyState(state);
 const memo=new Map(),visiting=new Set(),issues=new Map(),active=new Set(),computed=[];
 const issue=(target,reason,related=[])=>{
  const id=key(target)+':'+reason;
  if(!issues.has(id))issues.set(id,{target,reason,related});
 };
 function resolve(target){
  const k=key(target);
  if(memo.has(k))return memo.get(k);
  if(visiting.has(k)){issue(target,'cycle');return null;}
  visiting.add(k);
  let result=null;
  try{
   const obs=candidates(p,target,'observation'),rules=candidates(p,target,'rule');
   // A declared observation and a rule for the same output have no implicit
   // precedence. Multiple contradictory records are never decided by voting.
   if(obs.length+rules.length>1){issue(target,'ambiguous-binding',[...obs,...rules].map(n=>n.id));return null;}
   const n=obs[0]??rules[0];
   if(!n){issue(target,'missing-binding');return null;}
   active.add(n.id);
   if(n.binding!=='record-match')issue(target,'unconfirmed-binding',[n.id]);
   if(n.type==='observation'){result=n;return result;}
   const inputs=n.operands.map(resolve);
   if(inputs.some(x=>!x)){issue(target,'blocked-dependency',[n.id]);return null;}
   let value;
   try{value=compute(n.operator,inputs.map(x=>x.value));}
   catch{issue(target,'incompatible-operation',[n.id,...inputs.map(x=>x.id)]);return null;}
   const before=p.nodes.length;
   state=appendNode(state,{type:'derived',target:n.target,value,rule:n.id,inputs:inputs.map(x=>x.id)});
   p=state.payload;
   result=p.nodes.find(x=>x.type==='derived'&&x.rule===n.id&&JSON.stringify(x.inputs)===JSON.stringify(inputs.map(x=>x.id))&&JSON.stringify(x.value)===JSON.stringify(value));
   assert(result,'derived node not found');
   active.add(result.id);
   computed.push({id:result.id,rule:n.id,inputs:result.inputs,reused:p.nodes.length===before});
   return result;
  }finally{visiting.delete(k);memo.set(k,result);}
 }
 const requested=p.requested.map(target=>{
  const n=resolve(target);
  return {target,node:n?.id??null,value:n?.value??null,verification:'unverified'};
 });
 return {state,requested,issues:[...issues.values()],active:[...active],computed};
}
// Both extraction roles see the original snapshot, never each other's prose.
// Only the interactive arm can receive targeted feedback and recompute. A
// provider invocation is not a model-call count; adapters must report actual
// inference separately in the later comparative trial.
export async function runTypedGraph(initial,{mode='interactive',observationOperator=observe,ruleOperator=interpret,repairOperator=repair}={}){
 verifyState(initial);assert(['interactive','one-shot'].includes(mode));
 const trace=[],invocations={observation:0,rule:0,repair:0};
 const ask=async(role,fn,...args)=>{invocations[role]++;return fn(...args.map(x=>structuredClone(x)));};
 const [observations,rules]=await Promise.all([
  ask('observation',observationOperator,initial),
  ask('rule',ruleOperator,initial)
 ]);
 let state=merge(merge(initial,observations,'observation'),rules,'rule');
 let run=pass(state);
 trace.push({pass:1,issues:run.issues,computed:run.computed,active:run.active,invalidated:[]});
 let stop=run.issues.length?'unresolved':'candidate-complete';
 if(mode==='interactive'&&run.issues.length){
  // Do not request a replacement for an already blocked descendant. Ask
  // only for the unresolved binding or rule at the actual failure frontier.
  const frontier=run.issues.filter(x=>x.reason!=='blocked-dependency'&&x.reason!=='cycle');
  if(frontier.length){
   const rows=await ask('repair',repairOperator,run.state,frontier);
   state=merge(run.state,rows,null,new Set(frontier.map(x=>key(x.target))));
   if(state.sha256===run.state.sha256)stop='no-new-state';
   else{
    const previous=run;run=pass(state);
    const current=new Set(run.active);
    trace.push({pass:2,issues:run.issues,computed:run.computed,active:run.active,invalidated:previous.active.filter(id=>!current.has(id))});
    stop=run.issues.length?'repair-budget-exhausted':'candidate-complete';
   }
  }
 }
 return {schema:'neuralmesh-typed-graph-candidate-v1',mode,state:run.state,requested:run.requested,issues:run.issues,trace,invocations,stop,verified:false};
}
