// Bounded complementary operators for the record-and-rule trial.
import assert from 'node:assert/strict';
import {verifyState} from './typed-computation-state.mjs';
export const key=t=>JSON.stringify([t.entity,t.field,t.revision]);
const numeric=v=>v.kind==='integer'||v.kind==='decimal';
const boolean=v=>({kind:'boolean',value:v,unit:null});
const integer=(v,unit)=>{assert(v>=-1000000000n&&v<=1000000000n,'integer bound');return {kind:'integer',value:Number(v),unit};};
const minute=v=>{assert(Number.isInteger(v)&&v>=0&&v<1440,'day boundary unresolved');return {kind:'time',value:v,unit:'minute-of-day'};};
const scale=1000000n;
function scaled(v){
 assert(numeric(v),'numeric operands required');
 if(v.kind==='integer')return BigInt(v.value)*scale;
 const negative=v.value.startsWith('-'),[a,b]=v.value.replace(/^-/,'').split('.');
 const x=BigInt(a)*scale+BigInt(b.padEnd(6,'0'));
 return negative?-x:x;
}
function number(v,unit){
 if(v%scale===0n)return integer(v/scale,unit);
 const sign=v<0n?'-':'',n=v<0n?-v:v;
 assert(n<1000000000n*scale,'decimal bound');
 return {kind:'decimal',value:sign+String(n/scale)+'.'+String(n%scale).padStart(6,'0').replace(/0+$/,''),unit};
}
function same(a,b){assert.equal(a.unit,b.unit,'incompatible units');}
function comparison(a,b){
 same(a,b);
 if(numeric(a)&&numeric(b))return [scaled(a),scaled(b)];
 assert.equal(a.kind,b.kind,'incompatible types');
 return [a.value,b.value];
}
// No generated program execution or implicit physical-unit conversion.
export function compute(operator,args){
 const [a,b]=args;
 assert(args.length===(operator==='not'?1:2),'operator arity');
 switch(operator){
 case 'add':
  if(a.kind==='time'&&b.kind==='integer'&&b.unit==='minute')return minute(a.value+b.value);
  if(b.kind==='time'&&a.kind==='integer'&&a.unit==='minute')return minute(a.value+b.value);
  same(a,b);return number(scaled(a)+scaled(b),a.unit);
 case 'subtract':
  if(a.kind==='time'&&b.kind==='time')return integer(BigInt(a.value-b.value),'minute');
  if(a.kind==='time'&&b.kind==='integer'&&b.unit==='minute')return minute(a.value-b.value);
  same(a,b);return number(scaled(a)-scaled(b),a.unit);
 case 'multiply':{
  assert(a.unit==='1'||b.unit==='1','dimensional multiplication unsupported');
  const p=scaled(a)*scaled(b);assert(p%scale===0n,'decimal precision exceeded');
  return number(p/scale,a.unit==='1'?b.unit:a.unit);
 }
 case 'equal':{const [x,y]=comparison(a,b);return boolean(x===y);}
 case 'lte':{
  assert((numeric(a)&&numeric(b))||(a.kind==='time'&&b.kind==='time'),'ordered numeric/time operands required');
  const [x,y]=comparison(a,b);return boolean(x<=y);
 }
 case 'all':case 'any':
  assert(a.kind==='boolean'&&b.kind==='boolean','boolean operands required');
  return boolean(operator==='all'?a.value&&b.value:a.value||b.value);
 case 'not':assert(a.kind==='boolean','boolean operand required');return boolean(!a.value);
 default:throw Error('unknown operator');
 }
}
// Separate observation and rule specialists consume the same source snapshot.
// This deterministic JSONL adapter is also a strong parser control for Step 6.
// Arbitrary prose and unsupported records are not silently interpreted.
function extract(state,type,targets=null){
 const p=verifyState(state),wanted=targets===null?null:new Set(targets.map(key)),rows=[];
 for(const s of p.sources){
  let start=0;
  for(const line of s.text.split('\n')){
   let rec;try{rec=JSON.parse(line);}catch{}
   if(rec&&rec.type===type&&(!wanted||wanted.has(key(rec.target??{})))){
    rows.push({...rec,evidence:{source:s.id,start,end:start+line.length}});
   }
   start+=line.length+1;
  }
 }
 return rows;
}
export const observe=state=>extract(state,'observation');
export const interpret=state=>extract(state,'rule');
export function repair(state,issues){
 const targets=issues.map(x=>x.target);
 return [...extract(state,'observation',targets),...extract(state,'rule',targets)];
}
