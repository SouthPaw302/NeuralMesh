import assert from 'node:assert/strict';
import {test} from 'node:test';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {arithmetic,hash,wrap,unwrap} from './computation-primitives.mjs';
const read=async p=>JSON.parse(await fs.readFile(new URL(p,import.meta.url),'utf8'));
test('restricted Stage 13 grammar evaluates exact integers and rejects arbitrary code',()=>{
 assert.equal(arithmetic('(2+3)*4-1'),19);
 assert.equal(arithmetic('18*4-12'),60);
 assert.equal(arithmetic('14*3-7'),35);
 assert.equal(arithmetic('2-5'),-3);
 for(const s of ['import os','1 ** 2','1/2','1;2','1+','(1+2','9007199254740992','1000000000*1000000000','1 2'])assert.throws(()=>arithmetic(s),undefined,s);
});
test('legacy packet hashes remain byte-compatible with all persisted Stage 13 packets and results',async()=>{
 const packets=await read('./evidence/stage13/packets.json'),results=await read('./evidence/stage13/results.json');
 assert.equal(packets.length,20);assert.equal(results.length,5);
 for(const w of [...packets,...results]){assert.equal(hash(w.payload),w.sha256);assert.deepEqual(wrap(unwrap(w)),w);}
 const bad=structuredClone(packets[0]);bad.payload.case='tampered';assert.throws(()=>unwrap(bad));
});
test('historical Stage 13 dependency replay reproduces all five verified results without new inference',async()=>{
 const packets=await read('./evidence/stage13/packets.json'),results=await read('./evidence/stage13/results.json'),fixtures=await read('./distributed-fixtures.json'),truth=await read('./distributed-truth.json');
 const original={run:process.env.GITHUB_RUN_ID,commit:process.env.GITHUB_SHA};
 const cwd=process.cwd();
 // Stage 13 binds historical receipts to the original run and commit, and
 // model-lock readers expect embedded/ as the working directory.
 process.chdir(fileURLToPath(new URL('.',import.meta.url)));
 process.env.GITHUB_RUN_ID=packets[0].payload.run;
 process.env.GITHUB_SHA=packets[0].payload.commit;
 try{
  const {aggregate,arithmetic:legacy}=await import('./distributed-reasoning.mjs');
  const legacyMemory=await import('./experiential-memory.mjs');
  assert.equal(legacy,arithmetic);assert.equal(legacyMemory.wrap,wrap);assert.equal(legacyMemory.hash,hash);
  for(const c of fixtures){
   const byRole=Object.fromEntries(packets.filter(w=>w.payload.case===c.id).map(w=>[w.payload.role,w]));
   const result=aggregate(c,byRole);
   assert.deepEqual(result,results.find(w=>w.payload.case===c.id));
   assert.equal(result.payload.answer,truth[c.id].answer);
   const bad=structuredClone(byRole);bad.math.payload.outputs[0][0].generated_text='999999';
   assert.throws(()=>aggregate(c,bad));
   bad.math=wrap(bad.math.payload);assert.equal(aggregate(c,bad).payload.accepted,false);
   const stale=structuredClone(byRole);stale.math.payload.dependencies=['0'.repeat(64)];stale.math=wrap(stale.math.payload);assert.throws(()=>aggregate(c,stale));
  }
 }finally{process.chdir(cwd);for(const [k,v] of [['GITHUB_RUN_ID',original.run],['GITHUB_SHA',original.commit]]){if(v===undefined)delete process.env[k];else process.env[k]=v;}}
});
