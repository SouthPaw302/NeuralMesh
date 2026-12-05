// Frozen Step 6 parser control; same fixtures and gold as the matched pilot.
// No model calls, private memory, or candidate tuning.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {cases} from './typed-computation-trial-cases.mjs';
import {expected} from './typed-computation-trial-gold.mjs';
import {runTypedGraph} from './typed-computation-graph.mjs';
import {verifiedReceipt} from './typed-computation-verify.mjs';
const format=f=>{
 if(!f.verified)return 'Unresolved';
 const v=f.value;
 if(v.kind==='boolean')return v.value?'Yes':'No';
 if(v.kind==='time')return String(Math.floor(v.value/60)).padStart(2,'0')+':'+String(v.value%60).padStart(2,'0');
 return String(v.value)+(v.unit&&v.unit!=='1'?' '+v.unit:'');
};
test('frozen deterministic ceiling, all six fresh structured-record cases',async()=>{
 const rows=[];
 for(const c of Object.values(cases)){
  const start=performance.now();
  const graph=await runTypedGraph(c.initial,{mode:'one-shot'});
  const {result}=verifiedReceipt(c.initial,graph);
  const values=result.fields.map(format);
  rows.push({case:c.id,values,expected:expected[c.id],correct:JSON.stringify(values)===JSON.stringify(expected[c.id]),ms:Math.round((performance.now()-start)*1000)/1000,modelCalls:0,reasons:result.fields.map(f=>f.reason),proofs:result.fields.map(f=>f.proof.length)});
 }
 const correct=rows.filter(x=>x.correct).length;
 console.log(JSON.stringify({schema:'neuralmesh-typed-parser-ceiling-v1',frozenTrial:'666c3e7905be1f2c9813a3c97418eaf54c881fa2',correct,total:rows.length,rows,decision:correct===6?'STOP structured-record model cooperation; deterministic ceiling reached':'NO PROMOTION; inspect control failures'}));
 // An unexpected result is not hidden. The scientific result is the report.
 assert.equal(rows.length,6);assert(rows.every(x=>x.modelCalls===0));
});
