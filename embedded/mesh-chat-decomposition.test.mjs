import {test} from 'node:test';import assert from 'node:assert/strict';
import {decompose,requestFacets,taskProfile,scopedEvidence,taskData,reviewEvidence} from './mesh-chat-decomposition.mjs';
import {meshTier} from './mesh-chat-contract.mjs';
const q=(message,context='',history=[])=>({mode:'auto',message,context,history});
test('retains capacity, five groups, unique assignments and no accidental math',()=>{
 for(const message of ['Why is the sky blue?','Compare two battery technologies and recommend one for a home.','Explain collective intelligence with an example.','Evaluate the speed of 20 runners.','Write a story about a colony in space.']){
  const request=q(message),tasks=decompose(request);
  assert.equal(tasks.length,meshTier(request),message);
  assert.equal(new Set(tasks.map(t=>t.id)).size,tasks.length);
  assert.equal(new Set(tasks.map(t=>t.instruction)).size,tasks.length);
  assert.equal(new Set(tasks.map(t=>t.group)).size,5);
  assert(tasks.every(t=>t.role!=='math'));
  assert(tasks.every(t=>t.budget<=180&&t.focus.length>0));
 }
 assert.equal(decompose(q('Hello!')).length,0);
 assert.equal(decompose(q('Solve x^2 = 49')).length,0);
});
test('multiple questions are distributed without splitting comparison operands',()=>{
 const request=q('Compare solar and wind energy. Explain how a battery stores energy. Recommend a backup strategy.');
 const facets=requestFacets(request),tasks=decompose(request);
 assert.equal(facets.length,3);assert.match(facets[0],/solar and wind/);
 assert.equal(new Set(tasks.map(t=>t.facetIndex)).size,3);
 assert(tasks.some(t=>t.profile==='comparison'));
 assert(tasks.some(t=>t.profile==='explanation'));
 assert(tasks.some(t=>t.profile==='planning'));
 const dependent=q('Can components exhibit collective intelligence? Explain with an example.');
 assert.equal(requestFacets(dependent).length,1);
 assert(decompose(dependent).some(t=>t.group==='application'&&t.instruction.includes('explicitly requested')));
});
test('diagnosis, planning, comparison and creativity produce distinct task contracts',()=>{
 const samples=['Diagnose the runner latency and identify a bottleneck.','Compare two battery technologies.','Design a roadmap for the next release.','Imagine a civilization on a distant planet and write a story.'];
 const profiles=samples.map(s=>taskProfile(s,q(s)));
 assert.deepEqual(profiles,['diagnosis','comparison','planning','creative']);
 const plans=samples.map(s=>decompose(q(s)));
 assert.equal(new Set(plans.map(p=>p.find(t=>t.group==='reason').instruction)).size,4);
 assert(plans[0].some(t=>t.group==='application'&&/diagnostic check/.test(t.instruction)));
 assert(plans[2].some(t=>t.group==='critique'&&/rollback/.test(t.instruction)));
});
test('extractive QA receives a bounded real source, not an unsupported prompt',()=>{
 const request=q('Who discovered penicillin?','Alexander Fleming discovered penicillin in 1928.');
 const records=[{title:'Note',body:'The discovery was made by Alexander Fleming.',confidence:'documented'}];
 const tasks=decompose(request,records),extract=tasks.filter(t=>t.role==='reasoning');
 assert(extract.length>=1);assert.equal(extract[0].scope,'document');
 assert.equal(scopedEvidence(request,records,extract[0]),request.context);
 assert(extract.every(t=>scopedEvidence(request,records,t).length>0));
 assert(!decompose(q('Explain how penicillin works.'),records).some(t=>t.role==='reasoning'));
 assert(!decompose(q('What caused the discovery?')).some(t=>t.role==='reasoning'));
 const generative=tasks.find(t=>t.role!=='reasoning');
 assert.match(taskData(request,records,generative),/Assigned question or facet/);
 assert.match(taskData(request,records,generative),/Retrieved notes/);
});
test('follow-up uses prior user topic and keeps original request separate',()=>{
 const request=q('Why?', '',[{role:'user',content:'Tell me about distributed cognition.'},{role:'assistant',content:'It can divide work.'}]);
 assert.match(requestFacets(request)[0],/distributed cognition/);
 assert(decompose(request).every(t=>t.focus.includes('previous user topic')));
 assert.match(taskData(request,[],decompose(request)[0]),/Overall user request/);
});
test('specialists receive distinct work and extract evidence relevant to their assigned facet',()=>{
 const request=q('Who calibrated the pump? Who approved the valve?');
 const records=[{title:'Valve approval',body:'Morgan approved the valve.'},{title:'Calibration',body:'Alex calibrated the pump.'},{title:'Paint',body:'Dana painted the wall.'}];
 const tasks=decompose(request,records);
 const sources=tasks.filter(t=>t.role==='reasoning').map(t=>[t.focus,scopedEvidence(request,records,t)]);
 assert.deepEqual(sources.sort(),[['Who approved the valve?','Morgan approved the valve.'],['Who calibrated the pump?','Alex calibrated the pump.']]);
 const general=decompose(q('Can components exhibit intelligence? Explain with an example.'));
 assert(general.filter(t=>['intent','application','knowledge'].includes(t.group)).every(t=>t.role==='generation'));
 assert(general.some(t=>t.group==='critique'&&t.role==='coding'));
});
test('review notes preserve both claims and the source of an extracted answer',()=>{
 const rows=[{slot:'04',group:'reason',text:'The valve was approved.'},{slot:'08',group:'knowledge',text:'Still awaiting approval.'}];
 const tasks=[{id:'04',scope:'context'},{id:'08',scope:'memory',sourceIndex:0}];
 const route={target:'04',selected:['04','08'],edges:[{from:'08',opposite:true}]};
 const notes=reviewEvidence([{title:'Valve log',body:'Still awaiting approval.',locator:'https://example.invalid/log',revision:'r1'}],tasks,rows,route,380);
 assert.match(notes,/claim under review\] The valve was approved\./);
 assert.match(notes,/competing claim\] Still awaiting approval\./);
 assert.match(notes,/Evidence: Valve log \| https:\/\/example\.invalid\/log \| r1/);
});
