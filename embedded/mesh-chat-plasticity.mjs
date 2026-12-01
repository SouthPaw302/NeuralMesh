// Stage 14 posterior reliability + Stage 19 held-out retention gate.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {posteriorReliability} from './adaptive-reliability.mjs';
import {edgePattern,validateReflection} from '../cloud/lib/reflection-contract.mjs';
const hash=p=>createHash('sha256').update(JSON.stringify(p)).digest('hex');
const role=r=>['generation','coding','reasoning','math'].includes(r);
export function edgeIdentity(dst,src){
 return dst.profile+':'+dst.role+':'+dst.id+'<-'+src.role+':'+src.id;
}
export function validateWeights(stats){
 assert(stats&&typeof stats==='object'&&!Array.isArray(stats)&&Object.keys(stats).length<=10000);
 for(const [k,v] of Object.entries(stats)){assert(edgePattern.test(k));assert(v&&Object.keys(v).sort().join(',')==='trials,wins');assert(Number.isInteger(v.trials)&&v.trials>=0&&v.trials<=2000);posteriorReliability(v);}
 return stats;
}
// No free-form model judgment. Only a narrow, explicitly supplied key/value lookup
// with an exact requested answer and unambiguous literal source records is eligible.
export function exactReference(q){
 if(q.mode!=='auto'||q.history?.length||!q.context||q.context.length>4000)return null;
 const m=q.message.trim().match(/^What is the value of ([A-Za-z][A-Za-z0-9 _-]{0,39})\?\s*Answer with (?:the )?value only\.?$/i);
 if(!m)return null;
 const rows=q.context.trim().split(/\r?\n/),pairs=new Map();
 if(rows.length<2||rows.length>30)return null;
 for(const line of rows){const x=line.match(/^([A-Za-z][A-Za-z0-9 _-]{0,39}):[ \t]*([A-Za-z0-9][A-Za-z0-9 ._-]{0,79})$/);if(!x)return null;const key=x[1].trim().toLowerCase(),val=x[2].trim();if(pairs.has(key))return null;pairs.set(key,val);}
 const expected=pairs.get(m[1].trim().toLowerCase());
 if(!expected||new Set(pairs.values()).size!==pairs.size)return null;
 return {expected,alternatives:new Set(pairs.values())};
}
export function referenceHit(text,ref){
 // Only complete literal answers or a single Answer: prefix; abstain on prose.
 const value=String(text??'').trim().replace(/^Answer:\s*/i,'');
 return ref.alternatives.has(value)?value===ref.expected:null;
}
export function makeReflection(q,tasks,rows,reviews,graph,baseline,assisted,flags,answer){
 const status=x=>!x?'unavailable':x.flags.length?'fail':'pass';
 const ref=exactReference(q),verifiedOutcome=ref&&!flags.length?referenceHit(answer,ref):null;
 const out={version:2,independent:status(baseline),assisted:status(assisted),quality:flags.length?'rejected':'accepted',verifiedOutcome,groups:[]};
 if(verifiedOutcome!==true)return out;
 const byId=new Map(tasks.map(t=>[t.id,t])),bySlot=new Map(rows.map(r=>[r.slot,r])),targets=new Set(reviews.filter(r=>r.accepted).map(r=>r.synapticTarget));
 for(const target of [...targets].sort()){
  const dst=byId.get(target);if(!dst||!role(dst.role))continue;
  const groups=new Map();
  for(const c of graph.options[target]??[]){
   const src=byId.get(c.from),row=bySlot.get(c.from);if(!src||!role(src.role)||!row?.accepted)continue;
   const group=groups.get(c.group)??[];
   group.push({edge:edgeIdentity(dst,src),hit:referenceHit(row.text,ref),strength:c.strength});groups.set(c.group,group);
  }
  for(const g of groups.values())if(g.length>=2&&g.every(c=>c.hit!==null)&&g.some(c=>c.hit)&&g.some(c=>!c.hit))out.groups.push(g);
 }
 return validateReflection(out);
}
export const emptyCheckpoint=()=>({payload:{version:1,parent:null,stats:{},evaluated:[],metrics:null},sha256:hash({version:1,parent:null,stats:{},evaluated:[],metrics:null})});
export function verifyCheckpoint(w){
 assert(w&&w.sha256===hash(w.payload));const p=w.payload;
 assert.equal(p.version,1);assert(p.parent===null||/^[a-f0-9]{64}$/.test(p.parent));validateWeights(p.stats);
 assert(Array.isArray(p.evaluated)&&p.evaluated.length<=2000&&new Set(p.evaluated).size===p.evaluated.length&&p.evaluated.every(x=>/^[0-9a-f-]{36}$/i.test(x)));
 return p;
}
const choose=(g,stats)=>[...g].sort((a,b)=>b.strength*posteriorReliability(stats[b.edge]??{wins:0,trials:0})-a.strength*posteriorReliability(stats[a.edge]??{wins:0,trials:0})||a.edge.localeCompare(b.edge))[0].hit;
export function evaluatePlasticity(base,episodes){
 const p=verifyCheckpoint(base),used=new Set(p.evaluated);
 const fresh=episodes.filter(e=>!used.has(e.id)&&validateReflection(e.reflection).verifiedOutcome===true&&e.reflection.groups.length);
 // Independent chronological episode splits; never train on the held-out episodes.
 if(fresh.length<10||p.evaluated.length+fresh.length>2000)return {checkpoint:base,changed:false,reason:'insufficient-new-labeled-episodes'};
 const split=Math.max(6,Math.floor(fresh.length*.6)),train=fresh.slice(0,split),test=fresh.slice(split);
 if(test.length<4)return {checkpoint:base,changed:false,reason:'insufficient-holdout'};
 const stats=structuredClone(p.stats);
 for(const e of train)for(const g of e.reflection.groups)for(const c of g){const s=stats[c.edge]??={wins:0,trials:0};if(s.trials<2000){s.trials++;s.wins+=Number(c.hit);}}
 validateWeights(stats);
 const checks=test.flatMap(e=>e.reflection.groups.map(g=>({before:choose(g,p.stats),after:choose(g,stats)})));
 const before=checks.filter(x=>x.before).length,after=checks.filter(x=>x.after).length,regressions=checks.filter(x=>x.before&&!x.after).length;
 const promoted=after>before&&regressions===0;
 // Consumed holdout never becomes a training case in future batches.
 const payload={version:1,parent:base.sha256,stats:promoted?stats:p.stats,evaluated:[...p.evaluated,...fresh.map(e=>e.id)],metrics:{train:train.length,holdout:test.length,before,after,total:checks.length,regressions,promoted}};
 const checkpoint={payload,sha256:hash(payload)};verifyCheckpoint(checkpoint);
 return {checkpoint,changed:true,reason:promoted?'heldout-peer-selection-improved':'retained-previous-weights'};
}
