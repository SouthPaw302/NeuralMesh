// Sparse20's one-peer-per-competence-family graph adapted to semantic packets.
import assert from 'node:assert/strict';
import {unitVector} from './mesh-chat-bus.mjs';
import {stanceSignals} from './mesh-chat-synthesis.mjs';
import {posteriorReliability} from './adaptive-reliability.mjs';
import {edgeIdentity,validateWeights} from './mesh-chat-plasticity.mjs';
export const GROUPS=['intent','reason','knowledge','application','critique'];
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const clamp=x=>Math.max(0,Math.min(1,x));
const positive=x=>Math.max(0,x);
export function validatePrior(tasks,prior){
 assert(prior&&/^[a-f0-9]{64}$/.test(prior.checkpoint));
 assert.deepEqual(Object.keys(prior.affinity).sort(),tasks.map(t=>t.id).sort());
 const roles=[...new Set(tasks.map(t=>t.role))].sort();
 for(const t of tasks){assert.deepEqual(Object.keys(prior.affinity[t.id]).sort(),roles);assert(Object.values(prior.affinity[t.id]).every(x=>Number.isFinite(x)&&x>=-1&&x<=1));}
 if(prior.edgeStats!==undefined)validateWeights(prior.edgeStats);
 return prior;
}
export function buildSignals(q,tasks,rows,queryVector,prior,edgeStats=prior.edgeStats??{}){
 validatePrior(tasks,prior);assert(unitVector(queryVector));
 const byId=new Map(tasks.map(t=>[t.id,t])),good=rows.filter(r=>r.accepted&&unitVector(r.vector));
 const source=new Map(good.map(r=>[r.slot,r]));
 const stances=new Map(good.map(r=>[r.slot,stanceSignals({...q,message:byId.get(r.slot).focus??q.message},r.text)]));
 const base=Object.fromEntries(tasks.map(t=>[t.id,source.has(t.id)?clamp(dot(queryVector,source.get(t.id).vector)):0]));
 const incoming={},options={};
 for(const dst of tasks){
  const ownStance=stances.get(dst.id)??[];
  const candidates=good.filter(r=>r.slot!==dst.id).map(r=>{
   const src=byId.get(r.slot),rel=positive(dot(dst.vector,r.vector));
   const aff=clamp((prior.affinity[dst.id][src.role]+1)/2),sameFacet=src.facetIndex===dst.facetIndex;
   const reliability=posteriorReliability(edgeStats[edgeIdentity(dst,src)]??edgeStats[dst.id+'<-'+r.slot]??{wins:0,trials:0});
   const stance=stances.get(r.slot);
   const opposite=sameFacet&&ownStance.length===1&&stance.length===1&&ownStance[0]!==stance[0];
   // Signed activity is a conflict signal, not a vote on truth. Keep the counterclaim in text.
   const strength=.5*rel+.3*base[r.slot]+.2*aff,magnitude=strength*reliability;
   return {from:r.slot,group:r.group,weight:opposite?-magnitude:magnitude,reliability,opposite,strength,sameFacet,relevance:rel};
  }).filter(e=>Math.max(e.relevance,base[e.from])>=.15)
   .sort((a,b)=>Number(b.sameFacet)-Number(a.sameFacet)||Math.abs(b.weight)-Math.abs(a.weight)||a.from.localeCompare(b.from));
  options[dst.id]=candidates;
  incoming[dst.id]=GROUPS.map(g=>candidates.find(r=>r.group===g)).filter(Boolean);
 }
 const states=[base];
 for(let step=0;step<2;step++){
  const before=states.at(-1),after={};
  for(const t of tasks){
   const edges=incoming[t.id],den=edges.reduce((s,e)=>s+Math.abs(e.weight),0);
   const input=den?edges.reduce((s,e)=>s+e.weight*before[e.from],0)/den:0;
   after[t.id]=clamp(.65*base[t.id]+.35*input);
  }
  states.push(after);
 }
 return {incoming,options,states,checkpoint:prior.checkpoint,plasticityCheckpoint:prior.plasticityCheckpoint??null};
}
export function reviewRoute(graph,tasks,rows,review,focus){
 const preferred=review.id==='2'?'application':review.id==='1'?'knowledge':review.id==='3'?'critique':'reason';
 const accepted=new Map(rows.filter(x=>x.accepted&&unitVector(x.vector)).map(x=>[x.slot,dot(focus,x.vector)]));
 const active=graph.states.at(-1);
 const target=tasks.filter(t=>accepted.has(t.id)).sort((a,b)=>
  (Number(accepted.get(b.id)>=.15)-Number(accepted.get(a.id)>=.15))||
  (Number(b.group===preferred)-Number(a.group===preferred))||
  (accepted.get(b.id)-accepted.get(a.id))||(active[b.id]-active[a.id])||a.id.localeCompare(b.id))[0];
 if(!target)return {target:null,selected:[],edges:[]};
 let edges=graph.incoming[target.id];
 // Reserve a peer slot for a relevant counterclaim when the ranked inputs omit one.
 const competing=graph.options[target.id].find(e=>e.opposite);
 if(competing&&!edges.some(e=>e.opposite))edges=edges.map(e=>e.group===competing.group?competing:e);
 return {target:target.id,selected:[target.id,...edges.map(e=>e.from)],edges};
}
export function signalSummary(graph){
 const edges=Object.values(graph.incoming).flat();
 return {checkpoint:graph.checkpoint,plasticityCheckpoint:graph.plasticityCheckpoint,nodes:Object.keys(graph.incoming).length,links:edges.length,inhibitory:edges.filter(e=>e.opposite).length,cycles:graph.states.length-1,learnedEdgeObservations:edges.filter(e=>e.reliability!==.5).length};
}
