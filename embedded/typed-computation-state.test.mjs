import {test} from 'node:test';
import assert from 'node:assert/strict';
import {wrap} from './computation-primitives.mjs';
import {createState,appendNode,verifyState,inspectState,dependencies,descendants} from './typed-computation-state.mjs';
const field=(field,revision='r1')=>({entity:'probe-Q',field,revision});
const v=(value,unit='C')=>({kind:'integer',value,unit});
const obs=(target,value)=>({type:'observation',target,value});
const rule={type:'rule',target:field('residual'),operator:'subtract',operands:[field('reading'),field('reference')]};
const records=[obs(field('reading'),v(14)),obs(field('reference'),v(10)),rule,obs(field('reading'),v(15)),obs(field('reading','r2'),v(20))];
const lines=records.map(JSON.stringify);
const fixture=()=>createState({request:'development-probe',sources:[{name:'test-records',revision:'r1',text:lines.join('\n')}],requested:[field('residual')]});
function add(w,i,record=records[i]){
 const start=lines.slice(0,i).reduce((a,l)=>a+l.length+1,0),end=start+lines[i].length;
 return appendNode(w,{...record,evidence:{source:w.payload.sources[0].id,start,end}});
}
const last=w=>w.payload.nodes.at(-1).id;
function graph(){
 let w=fixture();w=add(w,0);const a=last(w);w=add(w,1);const b=last(w);w=add(w,2);const r=last(w);
 w=appendNode(w,{type:'derived',target:field('residual'),value:v(4),rule:r,inputs:[a,b]});
 return {w,a,b,r,d:last(w)};
}
test('exact bindings, typed intermediate operands and digest-stable replay',()=>{
 const {w,a,b,r,d}=graph();
 assert.deepEqual(verifyState(w),w.payload);
 assert.deepEqual(w.payload.nodes.map(n=>n.binding??n.verification),['record-match','record-match','record-match','unverified']);
 assert.deepEqual(dependencies(w,d),[r,a,b]);assert.deepEqual(descendants(w,a),[d]);
 assert.deepEqual(inspectState(w).requested,[{target:field('residual'),candidates:[d],verified:false}]);
 assert.deepEqual(add(add(fixture(),0),0),add(fixture(),0));
});
test('wrong referent, revision, unit or value never gains record-match status',()=>{
 for(const record of [obs(field('reference'),v(14)),obs(field('reading','r2'),v(14)),obs(field('reading'),v(14,'F')),obs(field('reading'),v(99))]){
  assert.equal(add(fixture(),0,record).payload.nodes[0].binding,'proposal');
 }
});
test('preserve contradiction and separate revision; no automatic newest-record inference',()=>{
 let w=add(add(add(fixture(),0),3),4);
 const s=inspectState(w);
 assert.equal(s.conflicts.length,1);assert.equal(s.conflicts[0].observations.length,2);
 assert.deepEqual(s.conflicts[0].target,field('reading'));
 assert.equal(s.observations,3);
});
test('reject missing sources, bad spans, unallowlisted operations and mismatched dependencies',()=>{
 const {w,a,b,r}=graph(),e={source:'0'.repeat(64),start:0,end:1};
 assert.throws(()=>appendNode(w,{...records[0],evidence:e}));
 assert.throws(()=>appendNode(w,{...records[0],evidence:{...e,source:w.payload.sources[0].id,end:999999}}));
 assert.throws(()=>add(fixture(),2,{...rule,operator:'eval'}));
 for(const x of [[b,a],[a,'0'.repeat(64)]])assert.throws(()=>appendNode(w,{type:'derived',target:field('residual'),value:v(4),rule:r,inputs:x}));
 assert.throws(()=>appendNode(w,{type:'derived',target:field('elsewhere'),value:v(4),rule:r,inputs:[a,b]}));
});
test('reject rehashed state forgery, missing dependencies and invented verification',()=>{
 const {w}=graph();
 for(const mutate of [p=>p.nodes[0].binding='verified',p=>p.nodes.at(-1).verification='verified',p=>p.nodes.splice(0,1),p=>p.nodes[0].value.value=999,p=>p.sources[0].text+=' altered',p=>p.nodes.push(p.nodes[0]),p=>p.nodes.reverse()]){
  const p=structuredClone(w.payload);mutate(p);assert.throws(()=>verifyState(wrap(p)));
 }
});
test('arbitrary prose evidence is only a proposal; no inference or truth guarantee',()=>{
 let w=createState({request:'prose',sources:[{name:'notes',revision:'r1',text:'Probe Q reads 14 C.'}],requested:[field('reading')]});
 w=appendNode(w,{...records[0],evidence:{source:w.payload.sources[0].id,start:0,end:w.payload.sources[0].text.length}});
 assert.equal(w.payload.nodes[0].binding,'proposal');
 assert.equal(inspectState(w).requested[0].verified,false);
});
test('bound state size and forbid untyped values, unsafe integers and unknown fields',()=>{
 assert.throws(()=>createState({request:'bad',sources:[{name:'x',revision:'r1',text:'x'.repeat(12001)}],requested:[field('reading')]}));
 for(const value of [v(Infinity),v(-0),v(1.5),v(1e12),{kind:'text',value:'x',unit:'C'},{kind:'time',value:1440,unit:'minute-of-day'},{kind:'other',value:1,unit:'C'}])assert.throws(()=>add(fixture(),0,obs(field('reading'),value)));
 assert.throws(()=>add(fixture(),0,{...records[0],verified:true}));
 assert.throws(()=>createState({request:'bad',sources:[],requested:[field('reading'),field('reading')]}));
});
