import {test} from 'node:test';
import assert from 'node:assert/strict';
import {rankRecords,formatBrain} from './brain-lookup.mjs';
import {isBrainRequest,brainQuery,brainSearch,brainCorrection,isBrainWrite} from './brain-intent.mjs';
const v=(a,b)=>[a,b,...Array(382).fill(0)];
const rows=[{id:'a',title:'Harness',body:'Agent runtime',confidence:'documented',locator:'https://example.invalid/a',revision:'abc',lexical:false},{id:'b',title:'Unrelated',body:'Other',lexical:false}];
test('semantic match, provenance, negative control and explicit route',async()=>{
 const embed=async text=>text.includes('Unrelated')?v(0,1):v(1,0);
 const out=await rankRecords(rows,'orchestration',embed);assert.equal(out.records.length,1);assert.equal(out.records[0].id,'a');
 assert.match(formatBrain({status:'matched',...out}),/Revision: abc/);
 assert.equal((await rankRecords(rows,'unrelated',async t=>t==='unrelated'?v(-1,0):v(1,0))).records.length,0);
 assert.equal(isBrainRequest({mode:'auto',message:'Second Brain: harness'}),true);
 assert.equal(brainQuery({message:'Second Brain: harness'}),'harness');
 assert.equal(isBrainRequest({mode:'generation',message:'Second Brain: harness'}),false);
 assert.equal(isBrainRequest({mode:'knowledge',message:'harness'}),true);
});
test('safe fallback, no match and no invented answer',async()=>{
 const out=await rankRecords([{...rows[0],lexical:true},rows[1]],'harness',async()=>{throw Error()});
 assert.equal(out.method,'lexical-fallback');assert.equal(out.records.length,1);
 assert.match(formatBrain({status:'no-match',records:[]}),/No matching evidence/);
 assert.match(formatBrain({status:'unavailable',records:[]}),/unavailable/);
});
test('private search commands opt into history, general knowledge, or a different project',()=>{
 assert.deepEqual(brainSearch({message:'Second Brain: calibration'}),{query:'calibration',purpose:'reference'});
 assert.deepEqual(brainSearch({message:'Second Brain: history: calibration'}),{query:'calibration',purpose:'history'});
 assert.deepEqual(brainSearch({message:'Second Brain: general: calibration'}),{query:'calibration',purpose:'general'});
 assert.deepEqual(brainSearch({message:'Second Brain: project Other Project: calibration'}),{query:'calibration',projectName:'Other Project',purpose:'development'});
});
test('owner corrections use the private writer and require an archived request ID',()=>{
 const request={mode:'auto',message:'Second Brain: correct 01234567-0123-4123-8123-0123456789AB: The sensor measures temperature.'};
 assert(isBrainWrite(request));
 assert.deepEqual(brainCorrection(request),{episode:'01234567-0123-4123-8123-0123456789ab',text:'The sensor measures temperature.'});
 assert.equal(brainCorrection({...request,message:'Second Brain: correct it: The sensor measures temperature.'}),null);
});
