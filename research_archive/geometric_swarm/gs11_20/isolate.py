"""No-model counterfactual: apply the same verifier to recorded Cortex candidates."""
import argparse,pathlib,json,collections
from protocol import *
HERE=pathlib.Path(__file__).resolve().parent
# Explicit sibling import, since protocol adds the GS01 parent to sys.path.
import importlib.util
_spec=importlib.util.spec_from_file_location("gs2_evaluation",HERE/"evaluate.py")
_mod=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_mod)
correct=_mod.correct
def read(p):return json.loads(pathlib.Path(p).read_text())
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=pathlib.Path(a.out)
 fixtures={t["id"]:t for t in read(HERE/"fixtures.json")["holdout"]};truth=read(HERE/"holdout_truth.json");rows=read(out/"GS19-RAW-RESULTS.json")
 u={r["task_id"]:r for r in rows if r["policy"]=="cortex_unverified"};v={r["task_id"]:r for r in rows if r["policy"]=="cortex_deterministic_verifier"};require(len(u)==len(v)==24,"paired count")
 hard=[];sem=[]
 for id,r in u.items():
  t=fixtures[id];ans=r["answer"];gold=truth[id]
  ishard=t["kind"]!="semantic";passed=checker(t,ans)is True if ishard else structured_semantic(t,ans)
  record={"task_id":id,"original_correct":correct(t,ans,gold),"verifier_pass":passed,"verified_correct":passed and correct(t,ans,gold),"original_status":r["status"],"measured_control_same_answer":canonical(ans)==canonical(v[id]["trace"][0]["output"].get("answer") if ishard else v[id]["trace"][0]["output"])}
  (hard if ishard else sem).append(record)
 def sums(rs):
  return {"cases":len(rs),"original_correct":sum(x["original_correct"]for x in rs),"original_wrong":sum(not x["original_correct"] for x in rs),"accepted":sum(x["verifier_pass"]for x in rs),"correct_accepted":sum(x["verified_correct"]for x in rs),"wrong_accepted":sum(x["verifier_pass"]and not x["original_correct"] for x in rs),"blocked_wrong":sum(not x["verifier_pass"]and not x["original_correct"]for x in rs),"separate_measured_control_same_candidate":sum(x["measured_control_same_answer"]for x in rs),"details":rs}
 result={"hard":sums(hard),"semantic_structural_only":sums(sem),"scope":"Exact same recorded Cortex-alone candidate rechecked offline. No new model inference, timing or scientific promotion comparison. This isolates deterministic gate from model variation."}
 (out/"GS19-VERIFIER-ISOLATION.json").write_text(json.dumps(result,indent=2)+"\n")
 print(json.dumps({k:{x:y for x,y in v.items()if x!="details"}for k,v in result.items()if isinstance(v,dict)},indent=2))
if __name__=="__main__":main()
