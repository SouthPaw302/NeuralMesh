"""Replay the exact fresh trial evidence without new inference or policy tuning."""
import argparse,tempfile,pathlib,json,collections,random,math
from protocol import *
HERE=pathlib.Path(__file__).resolve().parent
def read(p):return json.loads(pathlib.Path(p).read_text())
def main():
 pa=argparse.ArgumentParser();pa.add_argument("--out",required=True);pa.add_argument("--lock",required=True);a=pa.parse_args();out=pathlib.Path(a.out);lock=read(a.lock);reg=read(HERE/"preregistration.json");fixtures=read(HERE/"fixtures.json");top=topology()
 groups=[("calibration",fixtures["calibration"],"GS15-CALIBRATION-EVENTS.json"),("fixed",fixtures["holdout"],"GS19-fixed_det_triangles-EVENTS.json"),("adaptive",fixtures["holdout"],"GS19-adaptive_det_triangles-EVENTS.json")]
 results={}
 for name,tasks,filename in groups:
  rows=read(out/filename);by=collections.defaultdict(list)
  for r in rows:by[r["task_id"]].append(r)
  keys=list(by);random.Random(341112).shuffle(keys)
  order=[e for k in keys for e in by[k]]
  with tempfile.TemporaryDirectory() as tmp:
   b=Ledger(pathlib.Path(tmp)/"replay.sqlite",top,tasks,rows[0]["run_id"],lock)
   try:
    for r in order:b.admit(r)
    require({x["envelope_hash"]for x in b.export()}=={x["envelope_hash"]for x in rows},"replay mismatch")
   finally:b.close()
  det=[r for r in rows if r["role"]=="F" and r["model_revision"]==DET]
  sem=[r for r in rows if r["role"]=="F" and r["model_revision"]!=DET]
  results[name]={"events":len(rows),"hard_verifier_events":len(det),"hard_accepts":sum(r["payload"]["accepted"]for r in det),"semantic_verifier_events":len(sem),"semantic_agreement":sum(r["payload"]["accepted"]for r in sem),"semantic_symbolic_flags":sum(r["symbolic_verified"]for r in sem),"readouts":sum(r["role"]=="C"for r in rows),"shuffled_replay_passed":True}
  require(results[name]["semantic_symbolic_flags"]==0 and all(r["payload"]["independent_judge"] is None for r in det),"semantic/hard separation")
 trials=read(out/"GS19-RAW-RESULTS.json");require(len(trials)==144,"trial count")
 fields=("queue_wait_ms","cold_load_ms","active_inference_ms","verification_ms","deterministic_compute_ms")
 for t in trials:
  for k in fields:
   v=t[k];require(math.isfinite(v)and v>=0,"invalid timing")
   require(abs(v-sum(x.get(k,0.)or 0. for x in t["hop_timings"]))<.01,"timing mismatch")
  require(t["tokens_out"]<=240,"token ceiling")
  if t["kind"]!="semantic" and t["policy"] in ("deterministic_router","flat_review","fixed_det_triangles","adaptive_det_triangles"):
   require(t["calls"]==0 and t["falsifier_llm_calls"]==0 and t["status"]=="deterministic_verified","det route")
 q=read(out/"GS13-QUEUE-PROBE.json");require(len(q["outputs"])==4 and q["slots_per_model"]==1 and all(x["answer"].get("answer")==17 for x in q["outputs"]),"queue test")
 require(sum(x["metric"]["queue_wait_ms"]>50 for x in q["outputs"])>=3,"queue wait measured")
 frozen=read(out/"GS15-FROZEN-POLICY.json");require(frozen["hash"]==digest({k:v for k,v in frozen.items()if k!="hash"}),"policy drift")
 rt=read(out/"GS19-RUNTIME.json");require(rt["holdout_truth_opened"]is False and rt["weights_changed"]is False,"holdout protection")
 result={"all_trial_timers_reconciled":True,"queue_probe":q,"zero_routed_hard_llm_calls":True,"semantic_never_symbolically_certified":True,"frozen_policy_verified":True,"runs":results,"all_trials":len(trials)}
 (out/"GS20-REPLAY-AUDIT.json").write_text(json.dumps(result,indent=2)+"\n");print(json.dumps({k:v for k,v in result.items()if k!="queue_probe"},indent=2))
if __name__=="__main__":main()
