// Qualification requires comparable real work, not merely an answer or a manifest.
export function liveEligible(r){
 return r.status==='success'&&r.qualityPass===true&&r.planned===20&&r.assigned===20&&r.jobs===10&&
  r.manifest===true&&r.origin==='analytical-cortex'&&r.groups===5&&r.coverage===true&&
  Number.isInteger(r.accepted)&&r.accepted>=12&&r.accepted<=20&&r.completedSlots===20&&
  Number.isInteger(r.selected)&&r.selected>0&&Number.isFinite(r.assistedMs)&&r.assistedMs>0&&
  Number.isFinite(r.wallMs)&&r.wallMs>0&&
  (r.label!=='candidate'||(r.telemetry?.manifestAvailable===true&&r.telemetry.plannedSlots===20&&
   r.telemetry.assignedSlots===20&&r.telemetry.acceptedSlots===r.accepted&&
   r.telemetry.expectedJobs===10&&r.telemetry.receivedJobs===10&&r.telemetry.missingJobs===0&&
   r.telemetry.receivedPacketFiles===20&&r.telemetry.metricsFiles===10));
}
export function latencyReport(rows){
 const b=rows.filter(r=>r.label==='baseline'&&liveEligible(r)),a=rows.filter(r=>r.label==='candidate'&&liveEligible(r));
 const mean=x=>x.length?x.reduce((n,r)=>n+r.wallMs,0)/x.length:null;
 const before=mean(b),after=mean(a),matched=b.length===2&&a.length===2;
 const reduction=matched?(before-after)/before:null;
 return {schema:'neuralmesh-stage26-live-latency-v2',rows,eligibleBaseline:b.length,eligibleCandidate:a.length,baselineMeanMs:before,candidateMeanMs:after,reduction,pass:matched&&reduction>=.35,scope:'Paired authenticated dispatches; all 20 slots must complete, all five competence groups represented, genuine assisted output, and complete candidate job/packet/metric receipts. Candidate may use warmed caches. No private text or memory writes.'};
}
