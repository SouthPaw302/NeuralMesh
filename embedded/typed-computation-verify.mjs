// Independent replay from trusted caller input, never from graph trace/claims.
// This deliberately shares the bounded exact arithmetic semantics with the
// candidate and uses the deterministic record parser as the coverage control.
import assert from 'node:assert/strict';
import {appendNode,verifyState} from './typed-computation-state.mjs';
import {observe,interpret,compute,key} from './typed-computation-operators.mjs';
import {hash} from './computation-primitives.mjs';

const semantic=n=>JSON.stringify(n.type==='rule'?[n.operator,n.operands]:n.value);
const reason=(code)=>Object.assign(new Error(code),{code});
function fullRecords(initial){
 const p=verifyState(initial);assert.equal(p.nodes.length,0,'trusted input must be empty state');
 const rows=[...observe(initial),...interpret(initial)];
 const spans=new Set(rows.map(n=>JSON.stringify(n.evidence)));
 // Do not mistake a valid substring for a complete source corpus. All
 // nonblank lines must be supported records for this verifier to certify.
 for(const s of p.sources){
  let start=0;
  for(const line of s.text.split('\n')){
   if(line.trim()&&!spans.has(JSON.stringify({source:s.id,start,end:start+line.length})))throw reason('unsupported-source-format');
   start+=line.length+1;
  }
 }
 let state=initial;
 for(const row of rows)state=appendNode(state,row);
 const nodes=verifyState(state).nodes;
 if(nodes.some(n=>n.binding!=='record-match'))throw reason('unconfirmed-source-record');
 return nodes;
}
// Audit the trusted corpus independently of candidate coverage. A failed
// candidate must not be mistaken for evidence that the source is insufficient.
function sourceResolution(corpus,target,path=new Set(),memo=new Map()){
 const k=key(target);
 if(path.has(k))return {blockers:[{target,reason:'cyclic-source-dependency',evidence:[]}]};
 if(memo.has(k))return memo.get(k);
 const matches=corpus.filter(n=>key(n.target)===k);
 const unique=new Map(matches.map(n=>[n.type+':'+semantic(n),n]));
 const evidence=matches.map(n=>n.evidence);
 const blocked=(reason)=>({blockers:[{target,reason,evidence}]});
 let result;
 if(!matches.length)result=blocked('missing-source-binding');
 else if(unique.size!==1)result=blocked('conflicting-source-bindings');
 else{
  const n=matches[0];
  if(n.type==='observation')result={value:n.value,blockers:[]};
  else{
   const next=new Set(path);next.add(k);
   const inputs=n.operands.map(t=>sourceResolution(corpus,t,next,memo));
   const blockers=inputs.flatMap(x=>x.blockers);
   if(blockers.length)result={blockers:[...new Map(blockers.map(x=>[key(x.target)+':'+x.reason,x])).values()]};
   else try{result={value:compute(n.operator,inputs.map(x=>x.value)),blockers:[]};}
   catch{result=blocked('incompatible-operation');}
  }
 }
 // Cycles depend on the active path; do not cache them.
 if(!result.blockers.some(b=>b.reason==='cyclic-source-dependency'))memo.set(k,result);
 return result;
}

export function verifyTypedResult(initial,candidate){
 const trusted=verifyState(initial);
 assert.equal(trusted.nodes.length,0,'trusted input must be empty state');
 const failed=(why)=>({schema:'neuralmesh-verified-fields-v1',input:initial.sha256,fields:trusted.requested.map(target=>({target,verified:false,status:'invalid-input-or-candidate',value:null,reason:why,proof:[],blockers:[]})),complete:false});
 let corpus,p;
 try{
  corpus=fullRecords(initial);
  p=verifyState(candidate.state);
  assert.equal(candidate.schema,'neuralmesh-typed-graph-candidate-v1');
  for(const k of ['request','sources','requested','schema'])assert.deepEqual(p[k],trusted[k],'trusted input changed');
  assert(Array.isArray(candidate.requested)&&candidate.requested.length===trusted.requested.length);
  assert.deepEqual(candidate.requested.map(x=>x.target),trusted.requested);
 }catch(e){return failed(e.code==='unsupported-source-format'||e.code==='unconfirmed-source-record'?e.code:'invalid-candidate-or-source');}
 const byId=new Map(p.nodes.map(n=>[n.id,n]));
 const checked=new Map(),visiting=new Set();
 function replay(target,id){
  const cacheKey=key(target)+':'+id;
  if(checked.has(cacheKey))return checked.get(cacheKey);
  if(visiting.has(key(target)))throw reason('cyclic-proof');
  visiting.add(key(target));
  try{
   const matches=corpus.filter(n=>key(n.target)===key(target));
   const distinct=new Map(matches.map(n=>[n.type+':'+semantic(n),n]));
   if(!matches.length)throw reason('missing-source-binding');
   if(distinct.size!==1)throw reason('conflicting-source-bindings');
   const n=byId.get(id);
   if(!n||key(n.target)!==key(target))throw reason('missing-or-wrong-operand');
   let result;
   if(matches[0].type==='observation'){
    if(n.type!=='observation'||!matches.some(x=>x.id===n.id))throw reason('unsupported-observation');
    result={value:n.value,proof:[n.id]};
   }else{
    if(n.type!=='derived')throw reason('missing-derivation');
    const rule=byId.get(n.rule);
    if(!rule||!matches.some(x=>x.id===rule.id))throw reason('unsupported-rule');
    const inputs=rule.operands.map((t,i)=>replay(t,n.inputs[i]));
    let expected;
    try{expected=compute(rule.operator,inputs.map(x=>x.value));}
    catch{throw reason('incompatible-operation');}
    if(JSON.stringify(expected)!==JSON.stringify(n.value))throw reason('incorrect-derivation');
    result={value:expected,proof:[...new Set([rule.id,...inputs.flatMap(x=>x.proof),n.id])]};
   }
   checked.set(cacheKey,result);return result;
  }finally{visiting.delete(key(target));}
 }
 const fields=trusted.requested.map((target,i)=>{
  const claim=candidate.requested[i];
  try{
   const {value,proof}=replay(target,claim.node);
   if(JSON.stringify(value)!==JSON.stringify(claim.value))throw reason('incorrect-reported-value');
   return {target,verified:true,status:'verified-value',value,reason:null,proof,blockers:[]};
  }catch(e){
   const source=sourceResolution(corpus,target);
   const blockers=source.blockers;
   return {target,verified:false,status:blockers.length?'source-blocked':'candidate-failed',value:null,reason:blockers[0]?.reason??e.code??'invalid-derivation',proof:[],blockers};
  }
 });
 return {schema:'neuralmesh-verified-fields-v1',input:initial.sha256,candidate:candidate.state.sha256,fields,complete:fields.every(f=>f.verified)};
}
// Deterministic interface: only verified requested fields, no added claims.
export function renderVerified(result){
 const format=v=>{
  if(v.kind==='boolean')return v.value?'Yes':'No';
  if(v.kind==='time')return String(Math.floor(v.value/60)).padStart(2,'0')+':'+String(v.value%60).padStart(2,'0');
  return String(v.value)+(v.unit&&v.unit!=='1'?' '+v.unit:'');
 };
 return result.fields.map(f=>f.target.entity+'.'+f.target.field+' ['+f.target.revision+']: '+(f.verified?format(f.value):'Unresolved ('+(f.status==='candidate-failed'?'candidate failure: ':'')+f.reason+')')).join('\n');
}
export function verifiedReceipt(initial,candidate){
 const result=verifyTypedResult(initial,candidate);
 return {result,answer:renderVerified(result),sha256:hash(result)};
}
