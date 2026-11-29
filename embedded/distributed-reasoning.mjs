import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {expandedLock,loadExpanded,inferExpanded,validateExpanded,expandedDigest} from './expanded-specialists.mjs';
import {wrap,unwrap,hash} from './experiential-memory.mjs';

const run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
const read=async f=>JSON.parse(await fs.readFile(f,'utf8'));
async function save(f,p){await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p,null,2)+'\n');}
const roles=['translation','reasoning','math','coding'];
const digits=s=>s.match(/-?\d+(?:\.\d+)?/g)?.map(Number)??[];
const finalNumber=n=>digits(n[0].generated_text).at(-1)??null;
const integer=s=>{const a=digits(s);assert.equal(a.length,1,'expected one numeric quantity');assert(Number.isSafeInteger(a[0])&&a[0]>=0&&a[0]<=100000);return a[0];};
export function validateCase(c){
 assert(c&&/^[a-zA-Z0-9_-]{1,64}$/.test(c.id));
 for(const k of ['source','question','query','operation','boxesQuestion'])assert(typeof c[k]==='string'&&c[k].trim()&&c[k].length<=1000);
 assert.equal(digits(c.source).length,3);assert(digits(c.source).every(n=>Number.isSafeInteger(n)&&n>=0&&n<=100000));
 return c;
}
// Evaluate a tiny, integer-only arithmetic grammar. Never evaluate Python or JS.
export function arithmetic(s){
 s=s.trim().replace(/^```(?:python)?\s*([\s\S]*?)\s*```$/i,'$1').trim();
 assert(s.length<=120&&/^[0-9\s()+*\-]+$/.test(s),'expression outside arithmetic grammar');
 const tokens=s.match(/\d+|[()+*\-]/g)??[];assert(tokens.length<=40);
 let i=0;
 function atom(){const t=tokens[i++];if(t==='('){const v=expr();assert.equal(tokens[i++],')');return v;}assert(/^\d+$/.test(t??''));const n=Number(t);assert(Number.isSafeInteger(n)&&n<=1000000000);return n;}
 function product(){let n=atom();while(tokens[i]==='*'){i++;n*=atom();assert(Number.isSafeInteger(n));}return n;}
 function expr(){let n=product();while(tokens[i]==='+'||tokens[i]==='-'){const op=tokens[i++],r=product();n=op==='+'?n+r:n-r;assert(Number.isSafeInteger(n));}return n;}
 const n=expr();assert.equal(i,tokens.length);return n;
}
function inputs(c,role,prior){
 if(role==='translation')return [{specialist:role,text:c.source}];
 if(role==='reasoning'){const context=prior[0].payload.outputs[0][0].translation_text;return [c.boxesQuestion,c.question,c.query].map(text=>({specialist:role,text,context}));}
 const vals=prior[0].payload.outputs.map(x=>integer(x.answer));
 const expression=vals[0]+' * '+vals[1]+' - '+vals[2];
 if(role==='math')return [{specialist:role,text:'Calculate '+expression+'. Give the final numerical answer.'},{specialist:role,text:c.source+' '+c.operation+' Give the final numerical answer.'}];
 if(role==='coding')return [{specialist:role,text:'Write a Python arithmetic expression for '+expression+'. Return only the expression, without evaluating it.'}];
 throw Error('invalid role');
}
function dependencies(role,packets){return role==='translation'?[]:role==='reasoning'?[packets.translation]:[packets.reasoning];}
function check(c,role,w,packets){
 const p=unwrap(w);assert.equal(p.schema,'neuralmesh-distributed-packet-v1');assert.equal(p.case,c.id);assert.equal(p.case_sha,hash(c));assert.equal(p.role,role);assert.equal(p.run,run);assert.equal(p.commit,commit);assert.deepEqual(p.model,expandedLock[role]);
 const prior=dependencies(role,packets);
 assert.deepEqual(p.dependencies,prior.map(x=>x.sha256));const qs=inputs(c,role,prior);
 assert.deepEqual(p.inputs,qs);assert.deepEqual(p.input_digests,qs.map(expandedDigest));assert.equal(p.outputs.length,qs.length);
 for(let i=0;i<qs.length;i++)validateExpanded(role,qs[i],p.outputs[i]);
 return p;
}
export async function execute(c,role,packets={}){
 validateCase(c);assert(roles.includes(role));
 if(role==='reasoning')check(c,'translation',packets.translation,packets);
 if(role==='math'||role==='coding'){check(c,'translation',packets.translation,packets);check(c,'reasoning',packets.reasoning,packets);}
 const prior=dependencies(role,packets),qs=inputs(c,role,prior),pipe=await loadExpanded(role),outputs=[];
 try{for(const q of qs)outputs.push(await inferExpanded(role,q,pipe));}
 finally{await pipe.dispose();}
 const w=wrap({schema:'neuralmesh-distributed-packet-v1',case:c.id,case_sha:hash(c),role,run,commit,model:expandedLock[role],dependencies:prior.map(x=>x.sha256),inputs:qs,input_digests:qs.map(expandedDigest),outputs});
 check(c,role,w,packets);return w;
}
export function aggregate(c,packets){
 validateCase(c);for(const role of roles)check(c,role,packets[role],packets);
 const t=packets.translation.payload.outputs[0][0].translation_text;
 const extracted=packets.reasoning.payload.outputs.map(x=>integer(x.answer));
 const sourceNumbers=digits(c.source),expected=sourceNumbers[0]*sourceNumbers[1]-sourceNumbers[2];
 const math=finalNumber(packets.math.payload.outputs[0]),baseline=finalNumber(packets.math.payload.outputs[1]);
 let code=null;try{code=arithmetic(packets.coding.payload.outputs[0][0].generated_text);}catch{}
 const gates={source_quantities:JSON.stringify(extracted)===JSON.stringify(sourceNumbers),math_agreement:math===expected,code_agreement:code===expected};
 const accepted=Object.values(gates).every(Boolean);
 return wrap({schema:'neuralmesh-distributed-result-v1',case:c.id,run,commit,packet_hashes:roles.map(role=>packets[role].sha256),translation:t,extracted,math,code,baseline,gates,accepted,answer:accepted?expected:null});
}
async function collect(dir,id,role){return read(path.join(dir,id+'-'+role+'.json'));}
async function cli(){
 const [mode,id,role,dir='distributed-proof']=process.argv.slice(2);
 const fixtures=await read('distributed-fixtures.json');
 if(mode==='worker'){
  const c=fixtures.find(x=>x.id===id);assert(c);const packets={};
  if(role!=='translation')packets.translation=await collect(dir,id,'translation');
  if(role==='math'||role==='coding')packets.reasoning=await collect(dir,id,'reasoning');
  const w=await execute(c,role,packets);await save(path.join('distributed-out',id+'-'+role+'.json'),w);console.log(JSON.stringify({id,role,outputs:w.payload.outputs}));
 }else if(mode==='evaluate'){
  const truth=await read('distributed-truth.json'),details=[],allPackets=[],results=[];
  for(const c of fixtures){
   const packets={};for(const r of roles)packets[r]=await collect(id,c.id,r);
   const result=aggregate(c,packets),p=unwrap(result),g=truth[c.id];
   const correct=p.accepted&&p.answer===g.answer,quantities=p.extracted.filter((n,i)=>n===[g.a,g.b,g.c][i]).length;
   details.push({id:c.id,correct,quantities,code_correct:p.code===g.answer,baseline_correct:p.baseline===g.answer,answer:p.answer,baseline:p.baseline,gates:p.gates});
   allPackets.push(...roles.map(r=>packets[r]));results.push(result);
   if(c===fixtures[0]){
    const bad=structuredClone(packets);bad.math.payload.outputs[0][0].generated_text='999999';assert.throws(()=>aggregate(c,bad));
    bad.math=wrap(bad.math.payload);assert.equal(unwrap(aggregate(c,bad)).accepted,false);
    assert.throws(()=>arithmetic('import os'));assert.throws(()=>arithmetic('1 ** 2'));assert.equal(arithmetic('(2+3)*4-1'),19);
   }
  }
  const passed=details.filter(x=>x.correct).length,quantities=details.reduce((a,x)=>a+x.quantities,0),code=details.filter(x=>x.code_correct).length,baseline=details.filter(x=>x.baseline_correct).length;
  const metrics={schema:'neuralmesh-distributed-proof-v1',accepted:passed===5&&quantities===15&&code===5,run,commit,workers:20,collective:passed,isolated:baseline,quantities,code,packet_integrity_challenge:true,semantic_challenge:true,collective_model_calls:30,isolated_model_calls:5,details};
  await save(path.join(role,'metrics.json'),metrics);await save(path.join(role,'packets.json'),allPackets);await save(path.join(role,'results.json'),results);console.log(JSON.stringify(metrics));
 }else throw Error('unknown command');
}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)await cli();
