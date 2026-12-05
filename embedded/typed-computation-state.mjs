// Experimental per-request computational state. No model, database, network or
// production imports. Receipt integrity is not evidence of truth.
import assert from 'node:assert/strict';
import {hash,wrap,unwrap} from './computation-primitives.mjs';

const schema='neuralmesh-typed-state-v1';
const limit={sources:8,sourceChars:12000,nodes:128,outputs:16,span:4000};
const ops={add:2,subtract:2,multiply:2,equal:2,lte:2,all:2,any:2,not:1};
const isId=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
function object(x,keys){assert(x&&Object.getPrototypeOf(x)===Object.prototype,'expected plain object');assert.deepEqual(Object.keys(x).sort(),[...keys].sort(),'unexpected fields');}
function token(x){assert(typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$/.test(x),'invalid identifier');return x;}
function text(x,n){assert(typeof x==='string'&&x.length>0&&x.length<=n&&x.trim().length,'invalid text');return x;}
function field(x){object(x,['entity','field','revision']);return {entity:token(x.entity),field:token(x.field),revision:token(x.revision)};}
function value(x){
 object(x,['kind','value','unit']);
 const {kind,value:v,unit}=x;
 if(kind==='integer'){assert(Number.isSafeInteger(v)&&Math.abs(v)<=1e9&&!Object.is(v,-0));token(unit);}
 else if(kind==='decimal'){assert(typeof v==='string'&&/^-?(?:0|[1-9]\d{0,8})\.\d{1,6}$/.test(v)&&Number(v)!==0||typeof v==='string'&&/^0\.0{1,6}$/.test(v),'invalid decimal');token(unit);}
 else if(kind==='boolean'){assert(typeof v==='boolean'&&unit===null);}
 else if(kind==='text'){text(v,500);assert.equal(unit,null);}
 else if(kind==='time'){assert(Number.isInteger(v)&&v>=0&&v<1440&&unit==='minute-of-day');}
 else throw Error('unknown value kind');
 return {kind,value:v,unit};
}
const fieldKey=f=>JSON.stringify([f.entity,f.field,f.revision]);
function source(x){
 object(x,['name','revision','text']);
 const body={name:token(x.name),revision:token(x.revision),text:text(x.text,limit.sourceChars)};
 return {id:hash(body),...body};
}
function evidence(x,p){
 object(x,['source','start','end']);
 assert(isId(x.source));const s=p.sources.find(s=>s.id===x.source);assert(s,'unknown source');
 assert(Number.isInteger(x.start)&&Number.isInteger(x.end)&&x.start>=0&&x.end>x.start&&x.end<=s.text.length&&x.end-x.start<=limit.span,'invalid span');
 return {source:x.source,start:x.start,end:x.end};
}
// Structured record matching is narrow by design: a complete JSON line
// must contain the exact typed binding. Arbitrary prose spans are proposals.
// No claim is made that a supplied source is truthful or complete.
function matchRecord(p,e,expected,normalize){
 const s=p.sources.find(x=>x.id===e.source);
 if(e.start!==0&&s.text[e.start-1]!=='\n')return false;
 if(e.end!==s.text.length&&s.text[e.end]!=='\n')return false;
 try{return JSON.stringify(normalize(JSON.parse(s.text.slice(e.start,e.end))))===JSON.stringify(expected);}
 catch{return false;}
}
function observationRecord(x){object(x,['type','target','value']);assert.equal(x.type,'observation');return {type:'observation',target:field(x.target),value:value(x.value)};}
function ruleRecord(x){
 object(x,['type','target','operator','operands']);assert.equal(x.type,'rule');
 assert(Object.hasOwn(ops,x.operator),'operator not allowlisted');
 assert(Array.isArray(x.operands)&&x.operands.length===ops[x.operator],'wrong arity');
 return {type:'rule',target:field(x.target),operator:x.operator,operands:x.operands.map(field)};
}
function normalizeNode(x,p){
 assert(x&&typeof x==='object');
 if(x.type==='observation'||x.type==='rule'){
  const isObs=x.type==='observation';
  object(x,isObs?['type','target','value','evidence']:['type','target','operator','operands','evidence']);
  const {evidence:e,...record}=x;
  const normal=isObs?observationRecord:ruleRecord;
  const body=normal(record),ev=evidence(e,p);
  return {...body,evidence:ev,binding:matchRecord(p,ev,body,normal)?'record-match':'proposal'};
 }
 if(x.type==='derived'){
  object(x,['type','target','value','rule','inputs']);
  const target=field(x.target),v=value(x.value);
  assert(isId(x.rule));const rule=p.nodes.find(n=>n.id===x.rule);assert(rule?.type==='rule','missing rule');
  assert.deepEqual(target,rule.target,'rule output mismatch');
  assert(Array.isArray(x.inputs)&&x.inputs.length===rule.operands.length,'wrong input count');
  const inputs=x.inputs.map((id,i)=>{
   assert(isId(id));const node=p.nodes.find(n=>n.id===id);
   assert(node&&(node.type==='observation'||node.type==='derived'),'unknown operand');
   assert.deepEqual(node.target,rule.operands[i],'operand binding mismatch');
   return id;
  });
  // Step 5 will independently replay the operation. A supplied value never
  // gains verified status from a digest, a valid schema, or matching operands.
  return {type:'derived',target,value:v,rule:x.rule,inputs,verification:'unverified'};
 }
 throw Error('unknown node type');
}
function initial(x){
 object(x,['request','sources','requested']);
 const request=token(x.request);
 assert(Array.isArray(x.sources)&&x.sources.length<=limit.sources);
 const sources=x.sources.map(source);
 assert.equal(new Set(sources.map(s=>s.id)).size,sources.length,'duplicate source');
 assert.equal(new Set(sources.map(s=>JSON.stringify([s.name,s.revision]))).size,sources.length,'conflicting source revision');
 assert(Array.isArray(x.requested)&&x.requested.length>0&&x.requested.length<=limit.outputs);
 const requested=x.requested.map(field);
 assert.equal(new Set(requested.map(fieldKey)).size,requested.length,'duplicate requested field');
 return {schema,request,sources,requested,nodes:[]};
}
function insert(p,x){
 const n=normalizeNode(x,p),id=hash(n);
 if(p.nodes.some(y=>y.id===id))return p;
 assert(p.nodes.length<limit.nodes,'state capacity exceeded');
 return {...p,nodes:[...p.nodes,{id,...n}]};
}
export function createState(x){return wrap(initial(x));}
// Reconstruct the entire bounded state, checking provenance and topological
// ordering even when an attacker has recomputed the outer SHA-256.
export function verifyState(w){
 object(w,['payload','sha256']);const p=unwrap(w);
 object(p,['schema','request','sources','requested','nodes']);assert.equal(p.schema,schema);
 assert(Array.isArray(p.sources)&&p.sources.length<=limit.sources);
 assert(Array.isArray(p.nodes)&&p.nodes.length<=limit.nodes);
 let replay=initial({request:p.request,sources:p.sources.map(({id,...s})=>s),requested:p.requested});
 for(const n of p.nodes){
  assert(n&&typeof n==='object');const {id,binding,verification,...x}=n;
  replay=insert(replay,x);
 }
 assert.deepEqual(p,replay,'state replay mismatch');
 return structuredClone(replay);
}
export function appendNode(w,x){return wrap(insert(verifyState(w),x));}
export function dependencies(w,id){
 const p=verifyState(w),n=p.nodes.find(n=>n.id===id);assert(n,'unknown node');
 return n.type==='derived'?[n.rule,...n.inputs]:[];
}
export function descendants(w,id){
 const p=verifyState(w);assert(p.nodes.some(n=>n.id===id),'unknown node');
 const affected=new Set([id]);
 for(const n of p.nodes)if(n.type==='derived'&&[n.rule,...n.inputs].some(d=>affected.has(d)))affected.add(n.id);
 return [...affected].slice(1);
}
export function inspectState(w){
 const p=verifyState(w),groups=new Map();
 for(const n of p.nodes.filter(n=>n.type==='observation')){
  const key=fieldKey(n.target);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(n);
 }
 const conflicts=[...groups.values()].filter(g=>new Set(g.map(n=>JSON.stringify(n.value))).size>1).map(g=>({target:g[0].target,observations:g.map(n=>n.id)}));
 return {observations:p.nodes.filter(n=>n.type==='observation').length,rules:p.nodes.filter(n=>n.type==='rule').length,derived:p.nodes.filter(n=>n.type==='derived').length,conflicts,requested:p.requested.map(target=>({target,candidates:p.nodes.filter(n=>n.type!=='rule'&&fieldKey(n.target)===fieldKey(target)).map(n=>n.id),verified:false}))};
}
