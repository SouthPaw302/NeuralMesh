import pathlib,json,argparse,hashlib,statistics,math
from protocol import *
HERE=pathlib.Path(__file__).resolve().parent
def read(p):return json.loads(pathlib.Path(p).read_text())
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def correct(t,x,truth):
 if x is None:return False
 if t["kind"]=="semantic":return independent_correct(t,x,truth)
 if t["kind"]=="expression":
  try:return all(bounded_expr(x,v)==bounded_expr(truth["reference"],v)for v in truth["blind_tests"])
  except Exception:return False
 return canonical(x)==canonical(truth)
def pct(v,p):return sorted(v)[max(0,math.ceil(len(v)*p)-1)]if v else None
def summarize(rr,case,truth):
 actual=[(r,correct(case[r["task_id"]],r["answer"],truth[r["task_id"]])) for r in rr]
 answered=[(r,v)for r,v in actual if r["status"]!="abstained"];wrong=[r for r,v in answered if not v]
 return {"total":len(rr),"correct":sum(v for _,v in actual),"wrong_released":len(wrong),"abstained":len(rr)-len(answered),"calls":sum(r["calls"]for r in rr),"llm_falsifier_calls":sum(r["falsifier_llm_calls"]for r in rr),"tokens_in":sum(r["tokens_in"]for r in rr),"tokens_out":sum(r["tokens_out"]for r in rr),"tokens_complete":all(r["tokens_complete"]for r in rr),
 "median_wall_ms":statistics.median(r["wall_ms"]for r in rr),"p95_wall_ms":pct([r["wall_ms"]for r in rr],.95),"median_active_ms":statistics.median(r["active_inference_ms"]for r in rr),"sum_active_ms":sum(r["active_inference_ms"]for r in rr),"median_queue_ms":statistics.median(r["queue_wait_ms"]for r in rr),"sum_queue_ms":sum(r["queue_wait_ms"]for r in rr),"median_verification_ms":statistics.median(r["verification_ms"]for r in rr),"median_deterministic_compute_ms":statistics.median(r["deterministic_compute_ms"]for r in rr),"sum_cold_load_ms":sum(r["cold_load_ms"]for r in rr),"statuses":dict(__import__("collections").Counter(r["status"]for r in rr))
 }
def main():
 a=argparse.ArgumentParser();a.add_argument("--out",required=True);a=a.parse_args();out=pathlib.Path(a.out)
 reg=read(HERE/"preregistration.json");require(sha(HERE/"fixtures.json")==reg["fixtures_sha256"] and sha(HERE/"holdout_truth.json")==reg["holdout_truth_sha256"],"sealed hash")
 truth=read(HERE/"holdout_truth.json");case={t["id"]:t for t in read(HERE/"fixtures.json")["holdout"]};rows=read(out/"GS19-RAW-RESULTS.json");require(len(rows)==len(case)*len(reg["policies"]) and len({(r["task_id"],r["policy"])for r in rows})==len(rows),"complete paired trials")
 result={}
 for p in reg["policies"]:
  rr=[r for r in rows if r["policy"]==p];hard=[r for r in rr if r["kind"]!="semantic"];sem=[r for r in rr if r["kind"]=="semantic"]
  result[p]={**summarize(rr,case,truth),"hard":summarize(hard,case,truth),"semantic":summarize(sem,case,truth),"cases":[{"id":r["task_id"],"correct":correct(case[r["task_id"]],r["answer"],truth[r["task_id"]]),"status":r["status"],"answer":r["answer"]}for r in rr]}
 a=result["adaptive_det_triangles"];b=result["cortex_deterministic_verifier"];r=result["deterministic_router"];f=result["flat_review"]
 def gate(x,y):
  return {"accuracy":x["correct"]>=y["correct"],"abstention":x["abstained"]<=y["abstained"],"wrong":x["wrong_released"]<=y["wrong_released"],"active":x["median_active_ms"]<=1.1*y["median_active_ms"],"tokens":x["tokens_in"]+x["tokens_out"]<=1.1*(y["tokens_in"]+y["tokens_out"])}
 g=gate(a,b);matching_r=gate(a,r);matching_f=gate(a,f)
 hard_ok=all(result[p]["hard"]["wrong_released"]==0 for p in reg["policies"] if p!="cortex_unverified")
 routing_no_llm=all(result[p]["hard"]["calls"]==0 and result[p]["hard"]["llm_falsifier_calls"]==0 for p in ("deterministic_router","flat_review","fixed_det_triangles","adaptive_det_triangles"))
 report={"policies":result,"engineering":{"zero_wrong_hard_releases":hard_ok,"zero_llm_calls_on_routed_hard_tasks":routing_no_llm,"all_token_budgets":all(x["tokens_out"]<=240 for x in rows),"all_trials":len(rows)},"promotion_gate":g,"promotion_eligible":hard_ok and routing_no_llm and all(g.values()),"matched_routing_gate":matching_r,"matched_flat_review_gate":matching_f,"topology_value_supported":all(matching_r.values()) and all(matching_f.values()) and (a["correct"]>r["correct"]or a["correct"]>f["correct"]or a["wrong_released"]<r["wrong_released"]or a["wrong_released"]<f["wrong_released"]),"scope":"Semantic labels are evaluated against separately authored blind labels; structural semantic checks cannot establish truth. Active request timing includes prompt, decode and streaming, not pure kernel time."}
 (out/"GS19-BENCHMARK.json").write_text(json.dumps(report,indent=2)+"\n")
 for p,v in result.items():print(p,v["correct"],"wrong",v["wrong_released"],"abstain",v["abstained"],"calls",v["calls"],"wall",round(v["median_wall_ms"]),"active",round(v["median_active_ms"]),"token cost",v["tokens_in"]+v["tokens_out"],"hard",v["hard"]["correct"],"semantic",v["semantic"]["correct"])
 print("GATE",g,"promotion",report["promotion_eligible"],"topology",report["topology_value_supported"])
if __name__=="__main__":main()
