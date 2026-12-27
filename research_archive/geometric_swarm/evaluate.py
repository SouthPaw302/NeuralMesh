"""Independent sealed benchmark evaluator; never used by inference runtime."""
import argparse,hashlib,json,statistics,pathlib,math
from core import bounded_expr,canonical,digest
HERE=pathlib.Path(__file__).resolve().parent
def read(p):return json.loads(pathlib.Path(p).read_text())
def correct(t,r,truth):
 a=r.get("answer")
 if a is None:return False
 if t["kind"]=="expression":
  try:return all(bounded_expr(a,v)==bounded_expr(truth["reference"],v)for v in truth["blind_tests"])
  except Exception:return False
 return canonical(a)==canonical(truth)
def percentile(v,p):
 x=sorted(v);return x[max(0,math.ceil(len(x)*p)-1)] if x else None
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=pathlib.Path(a.out)
 pre=read(HERE/"preregistration.json");assert hashlib.sha256((HERE/"sealed_truth.json").read_bytes()).hexdigest()==pre["truth_sha256"]
 assert hashlib.sha256((HERE/"fixtures.json").read_bytes()).hexdigest()==pre["fixtures_sha256"]
 truth=read(HERE/"sealed_truth.json")["holdout"];cases={x["id"]:x for x in read(HERE/"fixtures.json")["holdout"]}
 rows=read(out/"GS09-RAW-RESULTS.json");assert len(rows)==len(cases)*len(pre["policies"])
 assert len({(r["task_id"],r["policy"])for r in rows})==len(rows)
 metrics={}
 for policy in pre["policies"]:
  rr=[r for r in rows if r["policy"]==policy];results=[{**r,"correct":correct(cases[r["task_id"]],r,truth[r["task_id"]])}for r in rr]
  answered=[r for r in results if r["status"]!="abstained"];errs=[r for r in answered if not r["correct"]]
  ttft=[m["metric"]["ttft_ms"]for r in rr for m in r["trace"]if m["metric"].get("ttft_ms") is not None]
  rss=[m["metric"]["rss_kib"]for r in rr for m in r["trace"]if m["metric"].get("rss_kib") is not None]
  metrics[policy]={"correct":sum(r["correct"]for r in results),"total":len(rr),"answered":len(answered),"false_accepts":len(errs),"abstained":len(rr)-len(answered),"inference_calls":sum(r["calls"]for r in rr),"input_tokens":sum(r["tokens_in"]for r in rr),"output_tokens":sum(r["tokens_out"]for r in rr),"token_counts_complete":all(r["tokens_known"]for r in rr),"median_case_ms":statistics.median(r["wall_ms"]for r in rr),"p95_case_ms":percentile([r["wall_ms"]for r in rr],.95),"median_ttft_ms":statistics.median(ttft)if ttft else None,"peak_sampled_process_rss_kib":max(rss)if rss else None,"model_loads":sum(len(r["loads"])for r in rr),"per_kind":{k:{"correct":sum(r["correct"]and r["kind"]==k for r in results),"total":sum(r["kind"]==k for r in results)}for k in sorted(set(r["kind"]for r in rr))},"details":[{"task":r["task_id"],"status":r["status"],"correct":r["correct"],"answer":r["answer"]}for r in results]}
 g=metrics["adaptive_triangles"];f=metrics["fixed_triangles"];base=max(metrics[p]["correct"]for p in ["direct_cortex","independent_solvers","legacy_allocator"])
 engineering=all(metrics[p]["false_accepts"]==0 for p in ["fixed_triangles","adaptive_triangles"])
 science=g["correct"]>=base and (g["false_accepts"]<f["false_accepts"] or g["median_case_ms"]<f["median_case_ms"])
 report={"schema":"GS/benchmark/1","metrics":metrics,"zero_false_accepts_geometric":engineering,"scientific_advantage_supported":science,"strongest_nongeometric_correct":base,"note":"Small authored held-out pilot. Latency includes actual model loading; process RSS is sampled, not system peak; baseline legacy allocator + executive are unmodified local imports, not a hosted runner end-to-end comparison."}
 (out/"GS09-BENCHMARK.json").write_text(json.dumps(report,indent=2)+"\n")
 for k,v in metrics.items():print(k,v["correct"],v["total"],"wrong",v["false_accepts"],"abstain",v["abstained"],"calls",v["inference_calls"],"med ms",round(v["median_case_ms"]))
 print("ENGINEERING",engineering,"SCIENCE",science)
if __name__=="__main__":main()
