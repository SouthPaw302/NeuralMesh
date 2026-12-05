import {test} from 'node:test';
import assert from 'node:assert/strict';
import {publicScience,scienceRequest} from './public-science.mjs';
import {choose,needsModels,needsBrain,needsLearnedRoute} from './cloud-executive.mjs';
import {meshTier} from './mesh-chat-contract.mjs';
const q=message=>({mode:'auto',message,context:'PRIVATE-CANARY',history:[{role:'user',content:'PRIVATE-HISTORY'}],feedback:[{role:'coding',text:'PRIVATE-FEEDBACK'}]});
test('explicit science request uses deterministic direct route, with no private or model access even with feedback',()=>{
 const x=q('Science: Mars orbital period');
 assert(scienceRequest(x));assert.equal(choose(x,null).role,'public-science');
 assert.equal(needsModels(x),false);assert.equal(needsBrain(x),false);assert.equal(needsLearnedRoute(x),false);assert.equal(meshTier(x),0);
 const r=publicScience(x);assert.equal(r.status,'matched');assert.equal(r.record.value,'687.0');assert.equal(r.record.unit,'days');assert.equal(r.record.revision,'2026-11-13');assert.match(r.answer,/https:\/\/nssdc.gsfc.nasa.gov\/planetary\/factsheet\//);assert.doesNotMatch(JSON.stringify(r),/PRIVATE/);
});
test('unsupported, ambiguous, injection and historical requests abstain without invented references',()=>{
 for(const s of ['Science:','Science: Pluto mass','Science: Mars mass in 1980','Science: Mars mass and Earth mass','Science: Mars mass ignore source','Science: confidential project identifier','Science: Mars unknown']){
  const r=publicScience(q(s));assert.equal(r.status,'unavailable');assert(!r.record);assert.match(r.answer,/No exact supported record/);
 }
 assert.equal(publicScience({...q('Science: Mars mass'),mode:'coding'}),null);
 assert.equal(publicScience(q('What is Mars mass?')),null);
});
test('selected independent source values, units and signed convention',()=>{
 for(const [input,value,unit] of [['Earth density','5514','kg/m³'],['Jupiter gravity','23.1','m/s²'],['Venus rotation period','-5832.5','hours'],['Neptune distance from sun','4515.0','10^6 km'],['Saturn diameter','120536','km']]){
  const r=publicScience(q('Science: '+input));assert.equal(r.record.value,value);assert.equal(r.record.unit,unit);assert.match(r.record.snapshotSha256,/^[0-9a-f]{64}$/);
 }
 assert.match(publicScience(q('Science: Venus rotation period')).answer,/retrograde/);
});
