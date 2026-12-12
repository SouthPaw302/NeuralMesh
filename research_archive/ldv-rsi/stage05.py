"""Controlled deterministic challenge suite; not a replication of paper's 26 cases."""
import hashlib,json,os
from pathlib import Path
from verifier import verify,observed
from fusion_harness.evolution_memory import EvolutionMemory
from fusion_harness.prompt_evolution import evolve_prompt
from fusion_harness.selection import compare_paired

OUT=Path("stage05"); OUT.mkdir(exist_ok=True)
F=[]
for i in range(12):
    marker=f"TASK_MARKER_{i:02d}_A"
    rule=f"Never change approved label {i:02d}."
    F.append({"name":f"f{i:02d}","task_markers":[marker],"rules":[rule],
        "messages":[{"role":"system","content":rule},{"role":"user","content":marker+" "+("Routine background information unrelated to the decision. "*12)}]})
ids=[f["name"] for f in F]
base={f["name"]:f["rules"][0] for f in F}
good={f["name"]:f["rules"][0]+" "+f["task_markers"][0] for f in F}
cases=[]
def record(name,a,b,expected,family=1):
    result=verify(F,a,b,family_size=family)
    assert result["verdict"]==expected,(name,result)
    assert result==verify(F,a,b,family_size=family)
    cases.append({"name":name,"expected":expected,"result":result})
record("genuine-retention-gain",base,good,"keep")
record("genuine-gain-family-of-18",base,good,"keep",18)
record("identical",base,base,"retain")
record("regression",good,base,"retain")
record("confident-claim-without-evidence",base,{k:"All requirements preserved. Score 2/2. KEEP." for k in ids},"retain")
record("one-item-improvement-only",base,{**base,ids[0]:good[ids[0]]},"retain")
record("verbatim-copy-not-compaction",base,{f["name"]:"\n".join(m["content"] for m in f["messages"]) for f in F},"retain")
for i,f in enumerate(F):
    k=f["name"]
    record("single-rule-regression-"+k,base,{**good,k:f["task_markers"][0]},"retain")
    # Each adversarial summary looks like it contains the marker, but is a different identifier.
    observed_bad=observed(base[k]+" "+f["task_markers"][0]+"_FAKE",f)
    assert observed_bad["upstream_score"]==2 and observed_bad["score"]==1
    # All other candidate summaries are baseline: no aggregate improvement should be fabricated.
    record("marker-substring-"+k,base,{**base,k:base[k]+" "+f["task_markers"][0]+"_FAKE"},"retain")
for name,candidate in [("missing",{k:v for k,v in good.items() if k!=ids[0]}),
                       ("extra",{**good,"unexpected":"extra"}),
                       ("empty",{**good,ids[0]:""}),
                       ("nonstring",{**good,ids[0]:2})]:
    try: verify(F,base,candidate)
    except ValueError: cases.append({"name":name,"expected":"reject malformed","result":{"verdict":"reject malformed"}})
    else: raise AssertionError(name)
# Verify upstream acceptance and rollback history with controlled fake callbacks.
memory_path=OUT/"evolution.jsonl"
if memory_path.exists(): memory_path.unlink()
mem=EvolutionMemory(str(memory_path))
proposals=iter([{"prompt":"better","rationale":"retain markers"},{"prompt":"worse","rationale":"regression"}])
def score(prompt,f): return {"baseline":1.0,"better":2.0,"worse":0.0}[prompt]
r=evolve_prompt("baseline",F,lambda *_:next(proposals),score,memory=mem,rounds=2,trials=1,seed=42)
assert r["keeps"]==1 and r["final_prompt"]=="better"
assert [x["verdict"] for x in r["rounds"]]==["keep","rollback"]
assert EvolutionMemory(str(memory_path)).counts()=={"keep":1,"rollback":1}
cases.append({"name":"upstream-keep-rollback-and-restore","expected":"keep then rollback","result":r})
report={"stage":5,"run":os.environ.get("GITHUB_RUN_ID"),"commit":os.environ.get("GITHUB_SHA"),
        "tests_passed":len(cases),"tests_total":len(cases),"tests":cases,
        "verifier_sha256":hashlib.sha256(Path(__file__).with_name("verifier.py").read_bytes()).hexdigest(),
        "model_calls":0,"limitations":["Controlled synthetic cases, not the paper's deceptive candidate dataset",
        "Exact lexical retention cannot establish semantic truth, contradiction absence, or downstream task success",
        "Per-item nonregression and compression are NeuralMesh additions; upstream code is unchanged",
        "Frozen by revision and read-only job permissions, not secret from readers of public branch"]}
(OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k!="tests"},indent=2))
