import {test} from 'node:test';
import assert from 'node:assert/strict';
import {buildSignals,reviewRoute,signalSummary,GROUPS} from './mesh-chat-signals.mjs';
import {posteriorReliability} from './adaptive-reliability.mjs';
const v=Array.from({length:384},(_,i)=>i===0?1:0);
const q={message:'Can components work together?',context:'',history:[],mode:'auto'};
const tasks=Array.from({length:20},(_,i)=>({id:String(i).padStart(2,'0'),group:GROUPS[Math.floor(i/4)],role:i%2?'coding':'generation',vector:v}));
const rows=tasks.map(t=>({slot:t.id,group:t.group,role:t.role,accepted:true,vector:v,text:t.id==='00'?'No, components cannot work together.':'Yes, components can work together.'}));
const prior={checkpoint:'a'.repeat(64),affinity:Object.fromEntries(tasks.map(t=>[t.id,{coding:.2,generation:.1}]))};
test('Sparse20 family graph contains 100 non-self directed edges and two bounded synchronous cycles',()=>{
 const g=buildSignals(q,tasks,rows,v,prior);assert.equal(signalSummary(g).links,100);assert.equal(g.states.length,3);
 for(const t of tasks){const edges=g.incoming[t.id];assert.equal(new Set(edges.map(e=>e.group)).size,5);assert(edges.every(e=>e.from!==t.id));}
 assert(signalSummary(g).inhibitory>0);assert(Object.values(g.states[2]).every(x=>x>=0&&x<=1));assert(g.states[1]['00']<g.states[0]['00']);
 const route=reviewRoute(g,tasks,rows,{id:'2',role:'coding'},v);assert.equal(tasks.find(t=>t.id===route.target).group,'application');assert.equal(route.selected.length,6);assert.equal(route.selected[0],route.target);
});
test('actual verified feedback changes edge strength through original Stage 14 posterior; absent data stays neutral',()=>{
 assert.equal(posteriorReliability({wins:5,trials:5}),6/7);
 const a=buildSignals(q,tasks,rows,v,prior),chosen=a.incoming['05'].find(x=>x.group==='intent');
 assert(chosen);assert.equal(chosen.reliability,.5);
 const b=buildSignals(q,tasks,rows,v,prior,{['05<-'+chosen.from]:{wins:0,trials:8}});
 assert(!b.incoming['05'].some(x=>x.from===chosen.from));
 assert.throws(()=>posteriorReliability({wins:3,trials:2}));
});
test('missing or rejected workers never transmit; 8-slot graph is valid',()=>{
 const small=tasks.filter(t=>['00','04','05','08','10','12','16','18'].includes(t.id));
 const rr=rows.filter(r=>small.some(t=>t.id===r.slot)).map(r=>r.slot==='12'?{...r,accepted:false,vector:null,text:''}:r);
 const p={...prior,affinity:Object.fromEntries(small.map(t=>[t.id,prior.affinity[t.id]]))};
 const g=buildSignals(q,small,rr,v,p);assert(Object.values(g.incoming).flat().every(e=>e.from!=='12'));assert(signalSummary(g).links<=40);
});
test('review surfaces a relevant counterclaim without misreading a different facet as a contradiction',()=>{
 const subset=tasks.filter(t=>['00','01','04','12','16'].includes(t.id)).map(t=>({
  ...t,facetIndex:t.id==='12'?1:0,focus:t.id==='12'?'Can magnets rust?':q.message
 }));
 const offTopic=[0,1,...Array(382).fill(0)];
 const replies=rows.filter(r=>subset.some(t=>t.id===r.slot)).map(r=>r.slot==='12'?{...r,text:'No, magnets cannot rust.'}:r.slot==='16'?{...r,vector:offTopic}:r);
 const p={...prior,affinity:Object.fromEntries(subset.map(t=>[t.id,prior.affinity[t.id]]))};
 const g=buildSignals(q,subset,replies,v,p,{'04<-00':{wins:0,trials:8}});
 assert(g.incoming['04'].some(e=>e.from==='01'));
 assert(!g.options['04'].some(e=>e.from==='16'));
 assert.equal(g.options['04'].find(e=>e.from==='12').opposite,false);
 const review=reviewRoute(g,subset,replies,{id:'0',role:'coding'},v);
 assert.equal(review.target,'04');
 assert(review.selected.includes('00'));
 assert(!review.selected.includes('01'));
 assert(review.edges.some(e=>e.from==='00'&&e.opposite));
 assert.equal(review.edges.length,g.incoming['04'].length);
});
