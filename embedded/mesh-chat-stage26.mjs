import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';

const profiles=Object.freeze({
 solver:{instruction:'Solve the assigned part directly. Preserve explicit premises, constraints and output requirements. Give a concise checkable conclusion.',temperature:.15},
 decomposer:{instruction:'Separate premises from irrelevant details, identify the governing rule, and give a concise checkable derivation or constraint summary.',temperature:.30},
 falsifier:{instruction:'Independently test the proposed conclusion against explicit premises, exceptions and rule precedence. Find a concrete counterexample if warranted; otherwise state the supported conclusion.',temperature:.45}
});
// Overlay profiles on five existing competence groups. Each group retains a solver
// and a decomposer; four groups also have a falsifier. Never change native QA semantics.
const assignments=['solver','decomposer','solver','falsifier','solver','decomposer','solver','falsifier','solver','decomposer','solver','solver','solver','decomposer','decomposer','falsifier','solver','decomposer','solver','falsifier'];
export function profileFor(id){
 const index=Number(id);assert(Number.isInteger(index)&&index>=0&&index<20);
 const name=assignments[index];return {name,...profiles[name]};
}
export function assignProfiles(tasks){
 // Preserve the authenticated original slot order and specialist assignment.
 if(tasks.length===20)return tasks.map(t=>({...t,decoding:profileFor(t.id)}));
 const small=['solver','decomposer','solver','solver','decomposer','solver','falsifier','falsifier'];
 return tasks.map((t,i)=>({...t,decoding:{name:small[i],...profiles[small[i]]}}));
}
export function generationOptions(profile){
 if(!profile||profile.name==='solver')return {do_sample:false};
 return {do_sample:true,temperature:profile.temperature,top_k:40,top_p:.9};
}
const gates=['premise','distraction','format'];
// Reviewer assessments are candidate-specific and cite a verbatim user-prompt span.
// Malformed or unsupported findings are UNKNOWN, not automatic rejection.
export function parseAudit(raw,selected,question){
 try{
  const value=JSON.parse(String(raw).trim());
  if(!Array.isArray(value)||value.length>selected.length)return [];
  const seen=new Set(),out=[];
  for(const v of value){
   if(!selected.includes(v.slot)||seen.has(v.slot))continue;
   seen.add(v.slot);
   const checks={};
   for(const g of gates){
    const item=v[g];
    if(item?.pass===true)checks[g]={state:'pass'};
    else if(item?.pass===false&&typeof item.quote==='string'&&item.quote.trim().length>=4&&question.includes(item.quote)&&typeof item.reason==='string'&&item.reason.trim().length>=5&&item.reason.length<=180)
     checks[g]={state:'fail',quote:item.quote,reason:item.reason};
    else checks[g]={state:'unknown'};
   }
   out.push({slot:v.slot,checks});
  }
  return out;
 }catch{return [];}
}
export function adjudicate(rows,reviews,question){
 const rejected=new Set(),challenged=new Set(),disputed=new Set();
 for(const row of rows){
  for(const g of gates){
   const reports=reviews.flatMap(r=>(r.audit??[]).filter(a=>a.slot===row.slot).map(a=>({review:r.slot,role:r.role,check:a.checks[g]})));
   const failures=reports.filter(r=>r.check?.state==='fail'&&question.includes(r.check.quote));
   if(failures.length)challenged.add(row.slot);
   const agreement=new Set(failures.map(r=>r.role)).size>=2;
   const passes=reports.some(r=>r.check?.state==='pass');
   if(agreement&&!passes)rejected.add(row.slot);
   if(failures.length&&(!agreement||passes))disputed.add(row.slot);
  }
 }
 return {rows:rows.filter(r=>!rejected.has(r.slot)),rejected:[...rejected],challenged:[...challenged],disputed:[...disputed]};
}
const count=(rows,key)=>Object.fromEntries([...new Set(rows.map(r=>r[key]))].filter(k=>typeof k==='string').sort().map(k=>[k,rows.filter(r=>r[key]===k).length]));
const safeNum=n=>Number.isFinite(n)&&n>=0?n:null;
const similarity=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===384&&b.length===384&&a.every(Number.isFinite)&&b.every(Number.isFinite)?Math.max(-1,Math.min(1,a.reduce((n,x,i)=>n+x*b[i],0))):null;
export async function waveTelemetry(root,leases,artifactPrefix){
 const jobs=[...new Set(leases.map(l=>l.job))],found=[],metrics=[];
 for(const job of jobs){
  const dir=path.join(root,artifactPrefix+job);
  const stat=await fs.stat(dir).catch(()=>null);
  if(!stat?.isDirectory())continue;
  found.push(job);
  try{const m=JSON.parse(await fs.readFile(path.join(dir,'metrics.json'),'utf8'));
   if(m.job===job&&Number.isFinite(m.finished)&&Number.isFinite(m.started)&&m.finished>=m.started)
    metrics.push({ms:m.finished-m.started,rss:safeNum(m.peakRssKiB),tokens:safeNum(m.tokens),slots:Array.isArray(m.slotMetrics)?m.slotMetrics.filter(s=>leases.some(l=>l.job===job&&l.slot===s.slot)).map(s=>({
     job,slot:s.slot,delivery:s.delivery,role:['generation','coding','math','reasoning'].includes(s.role)?s.role:null,
     model_load_ms:safeNum(s.model_load_ms),prompt_tokens:safeNum(s.prompt_tokens),completion_tokens:safeNum(s.completion_tokens),
     generation_ms:safeNum(s.generation_ms),embedding_ms:safeNum(s.embedding_ms),elapsed_ms:safeNum(s.elapsed_ms),
     accepted:s.accepted===true,failed:s.failed===true,token_count_method:s.token_count_method==='retokenized-rendered-prompt-and-raw-completion'?'retokenized-rendered-prompt-and-raw-completion':'not-generative-or-unavailable'
    })):[]});
  }catch{}
 }
 let packetFiles=0;
 for(const l of leases)if((await fs.stat(path.join(root,artifactPrefix+l.job,l.slot+'.txt')).catch(()=>null))?.isFile())packetFiles++;
 const expectedJobs=jobs.length,expectedSlots=leases.length;
 return {expectedJobs,receivedJobs:found.length,missingJobs:expectedJobs-found.length,artifactDropRate:expectedJobs?(expectedJobs-found.length)/expectedJobs:null,expectedSlots,receivedPacketFiles:packetFiles,missingPacketFiles:expectedSlots-packetFiles,metricsFiles:metrics.length,slotMetrics:metrics.flatMap(m=>m.slots),batchMs:metrics.map(m=>m.ms),peakRssKiB:metrics.reduce((a,m)=>m.rss===null?a:Math.max(a??0,m.rss),null),completionTokens:metrics.length===expectedJobs&&metrics.every(m=>m.tokens!==null)?metrics.reduce((n,m)=>n+m.tokens,0):null};
}
export function summary({p,operations,initial,retryLeases,wave1,wave2,rows,reviews,audit,baseline,assisted,wallMs,agreement,missingReviews}){
 const attempts=x=>Array.isArray(x?.attempts)?x.attempts.map(a=>({tokens:safeNum(a.tokens),ms:safeNum(a.ms)})):null;
 const pairs=[];for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++){const x=similarity(rows[i].vector,rows[j].vector);if(x!==null)pairs.push(x);}
 const against=rows.map(r=>similarity(r.vector,baseline?.vector)).filter(x=>x!==null);
 const mean=x=>x.length?x.reduce((a,b)=>a+b,0)/x.length:null;
 return {schema:'neuralmesh-stage26-telemetry-v1',wallMs:safeNum(wallMs),plannedSlots:p.tasks.length,assignedSlots:operations.assigned,acceptedSlots:operations.accepted,retrySlots:operations.retried,recoveredSlots:operations.recovered,recoveryRate:operations.retried?operations.recovered/operations.retried:null,retryTriggers:initial?count(initial.filter(r=>retryLeases.some(l=>l.slot===r.slot)),'status'):null,initialStatuses:initial?count(initial,'status'):null,finalStatuses:operations.slots.length?count(operations.slots,'status'):null,manifestAvailable:operations.slots.length===p.tasks.length,wave1,wave2,review:{received:reviews.length,missing:missingReviews.length,rejected:reviews.filter(r=>!r.accepted).length,challenged:audit.challenged.length,disqualified:audit.rejected.length,disputed:audit.disputed.length,semanticAgreement:agreement??null},similarity:{workerMean:mean(pairs),baselineMean:mean(against),label:'cosine similarity; not correctness'},cortex:{independentMs:safeNum(baseline?.inferenceMs),assistedMs:safeNum(assisted?.inferenceMs),independentAttempts:attempts(baseline),assistedAttempts:attempts(assisted)}};
}

// Deterministic, deliberately narrow final-output format check; no answer literals.
export function explicitFormatFlags(question,text){
 if(!/\b(?:(?:reply|answer|respond|give[^.?!]{0,40})\s+(?:with |in )?one (?:complete )?sentence only|(?:reply|answer|respond)\s+(?:with |in )?only one (?:complete )?sentence)\b/i.test(question))return [];
 const s=String(text??'').trim();
 if(!s)return ['explicit-sentence-format'];
 const segments=[...new Intl.Segmenter('en',{granularity:'sentence'}).segment(s)].filter(x=>x.segment.trim());
 return segments.length===1&&!/\n\s*(?:[-*]|\d+[.)])\s+/.test(s)?[]:['explicit-sentence-format'];
}
