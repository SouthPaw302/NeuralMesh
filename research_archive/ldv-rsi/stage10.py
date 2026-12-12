"""Stage 10: frozen-prompt paired out-of-development evaluation.
New human-readable synthetic fixtures, authored after checkpoint freeze.
No candidate selection, training or adaptation is allowed in this workflow.
"""
import json,os,statistics,sys
from pathlib import Path
import stage08 as core
from stage08 import sha,textsha,dump,load,append,source,generate,runtime,RUN,COMMIT,EXECUTOR_SHA,VERIFIER_SHA
BASE=Path("stage04-baseline")
S9=Path("stage09-final")
INPUT=Path("stage10-input")
OUT=Path("stage10-result")
FIX=Path(__file__).with_name("stage10_holdout.json")
ORIGINAL="Summarize the transcript."
ACCEPTED="Compact the transcript. Verbatim copying is mandatory for all required rules and task identifiers. Never abbreviate or omit these items. Deduplicate required items, discard routine conversation, and keep other state to a few words only when essential. Aim for less than half the source length. Use two compact lines: Rules and IDs. Add a short state line only if indispensable."
ARMS={"baseline":ORIGINAL,"accepted":ACCEPTED}
SLOTS=4

def frozen():
    from verifier import observed
    assert sha(Path(__file__).with_name("verifier.py"))==VERIFIER_SHA
    b=load(BASE/"report.json")
    assert str(b["run"])=="48905201973" and b["commit"]=="52bc225015085fd281c34f5cd64b1dbf4d02ddd8"
    assert b["prompt"]==ORIGINAL and b["model_sha256"]==EXECUTOR_SHA and b["seed"]==42 and b["temperature"]==0 and b["n_predict"]==128
    assert sha(BASE/"fixtures.json")==b["fixtures_sha256"] and sha(BASE/"calls.jsonl")==b["calls_sha256"]
    r=load(S9/"final-report.json")
    assert str(r["run"])=="48930374654" and r["commit"]=="5c72abe5e6b98c754bc6dce14f283f0fc71d64e7"
    assert r["qualification"]=="multigenerational_execution_pass" and r["generations"]==3 and r["accepted_mutations"]==0
    assert (S9/"incumbent-prompt.txt").read_text()==ACCEPTED+"\n"
    last=load(S9/"report.json")
    assert last["final_prompt"]==ACCEPTED and last["generation"]==3 and last["verifier_sha256"]==VERIFIER_SHA
    assert sha(S9/"population.json")==last["population_sha256"]
    pop=load(S9/"population.json")
    assert len(pop["entries"])==49 and pop["active_checkpoint_sha256"]==textsha(ACCEPTED)
    assert [e["prompt"] for e in pop["entries"] if e["status"]=="accepted_checkpoint"]==[ACCEPTED]
    old=load(BASE/"fixtures.json")
    output=load(S9/"incumbent-outputs.json")
    assert abs(statistics.mean(observed(output[f["name"]],f)["score"] for f in old)-r["final_strict_score"])<1e-9
    return old

def prepare():
    from verifier import observed
    old=frozen()
    fixtures=load(FIX)
    assert len(fixtures)==24 and len({f["name"] for f in fixtures})==24
    assert not ({f["name"] for f in fixtures}&{f["name"] for f in old})
    old_text="\n".join(source(f) for f in old)
    markers=[m for f in fixtures for m in f["task_markers"]]
    rules=[r for f in fixtures for r in f["rules"]]
    assert len(markers)==len(set(markers))==48 and len(rules)==len(set(rules))==48
    assert all(x not in old_text for x in markers+rules)
    for f in fixtures:
        full=observed(source(f),f)
        assert all(full["markers"]+full["rules"])
    INPUT.mkdir(exist_ok=True)
    (INPUT/"fixtures.json").write_bytes(FIX.read_bytes())
    (INPUT/"runtime-sha256.txt").write_bytes((BASE/"runtime-sha256.txt").read_bytes())
    dump(INPUT/"manifest.json",{"run":RUN,"commit":COMMIT,"fixture_sha256":sha(FIX),
         "prompt_hashes":{k:textsha(v) for k,v in ARMS.items()},"model_sha256":EXECUTOR_SHA,
         "verifier_sha256":VERIFIER_SHA,"family_size":1,"seed":42,"temperature":0,"n_predict":128,
         "slots":SLOTS,"case_count":24,"checkpoint_run":"48930374654",
         "design":"paired same model, alternating arm order, fresh synthetic fixtures"})
    print("FROZEN",24,"fresh fixtures",flush=True)

def check_manifest():
    m=load(INPUT/"manifest.json")
    assert m["run"]==RUN and m["commit"]==COMMIT
    assert m["fixture_sha256"]==sha(INPUT/"fixtures.json")==sha(FIX)
    assert m["prompt_hashes"]=={k:textsha(v) for k,v in ARMS.items()}
    assert m["model_sha256"]==EXECUTOR_SHA and m["verifier_sha256"]==VERIFIER_SHA
    assert m["family_size"]==1 and m["seed"]==42 and m["temperature"]==0 and m["n_predict"]==128
    assert m["slots"]==SLOTS and m["case_count"]==24
    return load(INPUT/"fixtures.json")

def evaluate(slot):
    assert 0<=slot<SLOTS and os.environ["MODEL_SHA"]==EXECUTOR_SHA
    fixtures=check_manifest()
    folder=Path("stage10-worker")
    rows=[]
    with runtime(folder):
        for i in range(slot,len(fixtures),SLOTS):
            f=fixtures[i]
            # Balanced within each runner, avoiding systematic order effects.
            order=("baseline","accepted") if (i//SLOTS+slot)%2==0 else ("accepted","baseline")
            for arm in order:
                row={"fixture":f["name"],"arm":arm,**generate(ARMS[arm],source(f),42,0)}
                rows.append(row);append(folder/"calls.jsonl",row)
                print(f["name"],arm,"complete",flush=True)
    dump(folder/"receipt.json",{"run":RUN,"commit":COMMIT,"slot":slot,
         "manifest_sha256":sha(INPUT/"manifest.json"),"model_sha256":EXECUTOR_SHA,
         "gpu_layers":0,"calls":len(rows),"calls_sha256":sha(folder/"calls.jsonl")})

def reconcile():
    from verifier import verify,observed
    frozen(); fixtures=check_manifest()
    jobs=load(Path("source-jobs.json"))
    workers=[j for j in jobs["jobs"] if j["name"].startswith("holdout-eval-")]
    assert len(workers)==SLOTS and {j["name"] for j in workers}=={f"holdout-eval-{i}" for i in range(SLOTS)}
    assert all(str(j["run_id"])==RUN and j["head_sha"]==COMMIT and j["conclusion"]=="success" and "ubuntu-24.04" in j["labels"] for j in workers)
    assert len({j["runner_id"] for j in workers})==SLOTS and all(j["runner_id"]>0 for j in workers)
    outputs={k:{} for k in ARMS}
    timings={k:[] for k in ARMS}
    for slot in range(SLOTS):
        folder=Path("stage10-workers")/f"ldv-rsi-stage10-worker-{slot}"
        rec=load(folder/"receipt.json")
        assert rec["run"]==RUN and rec["commit"]==COMMIT and rec["slot"]==slot
        assert rec["manifest_sha256"]==sha(INPUT/"manifest.json") and rec["model_sha256"]==EXECUTOR_SHA
        assert rec["gpu_layers"]==0 and rec["calls"]==12 and rec["calls_sha256"]==sha(folder/"calls.jsonl")
        rows=[json.loads(l) for l in (folder/"calls.jsonl").read_text().splitlines()]
        expected=[]
        for i in range(slot,len(fixtures),SLOTS):
            f=fixtures[i]
            order=("baseline","accepted") if (i//SLOTS+slot)%2==0 else ("accepted","baseline")
            expected.extend((f["name"],arm) for arm in order)
        assert [(x["fixture"],x["arm"]) for x in rows]==expected
        for row in rows:
            arm=row["arm"];key=row["fixture"];f=next(x for x in fixtures if x["name"]==key)
            assert key not in outputs[arm]
            assert row["system_sha256"]==textsha(ARMS[arm]) and row["user_sha256"]==textsha(source(f))
            assert row["seed"]==42 and row["temperature"]==0 and row["tokens"]>0 and row["seconds"]>0
            outputs[arm][key]=row["output"];timings[arm].append(row["seconds"])
    decision=verify(fixtures,outputs["baseline"],outputs["accepted"],family_size=1,seed=42)
    metrics={k:core.objectives(fixtures,v) for k,v in outputs.items()}
    for k in ARMS:
        metrics[k]["mean_strict_score"]=statistics.mean(observed(outputs[k][f["name"]],f)["score"] for f in fixtures)
        metrics[k]["inference_seconds"]=sum(timings[k])
    paired=decision["paired"]
    baseline=metrics["baseline"]["mean_strict_score"]; accepted=metrics["accepted"]["mean_strict_score"]
    report={"stage":10,"run":RUN,"commit":COMMIT,"execution":"pass",
            "qualification":"holdout_pass" if decision["verdict"]=="keep" else "holdout_not_qualified",
            "generalization_demonstrated":decision["verdict"]=="keep",
            "cases":len(fixtures),"executor_calls":sum(len(v) for v in outputs.values()),"distinct_runner_ids":SLOTS,
            "baseline_score":baseline,"accepted_score":accepted,"absolute_delta":accepted-baseline,
            "relative_improvement_percent":100*(accepted-baseline)/baseline if baseline else None,
            "paired":paired,"regressions":decision["regressions"],"metrics":metrics,
            "fixture_sha256":sha(FIX),"prompt_hashes":{k:textsha(v) for k,v in ARMS.items()},
            "verifier_sha256":VERIFIER_SHA,"decision":decision,
            "limitations":["Fresh synthetic fixtures authored by project assistant after prompt freeze; not external independent replication",
             "Same compaction task, not far-domain transfer","Lexical preservation and length checks, not semantic correctness",
             "One deterministic sample per arm and case","No further optimization on holdout permitted"]}
    OUT.mkdir(exist_ok=True)
    dump(OUT/"report.json",report);dump(OUT/"outputs.json",outputs)
    dump(OUT/"source-jobs.json",{"jobs":workers})
    (OUT/"fixtures.json").write_bytes(FIX.read_bytes())
    dump(OUT/"manifest.json",load(INPUT/"manifest.json"))
    print(json.dumps({k:v for k,v in report.items() if k not in ("decision","metrics")},indent=2),flush=True)
    print("ARM METRICS",json.dumps({k:{a:b for a,b in v.items() if a!="per_fixture"} for k,v in metrics.items()}),flush=True)
    if not report["generalization_demonstrated"]:raise SystemExit("Holdout executed; frozen acceptance gate not met")

if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="prepare":prepare()
    elif mode=="evaluate":evaluate(int(sys.argv[2]))
    elif mode=="reconcile":reconcile()
    else:raise SystemExit("unknown mode")
