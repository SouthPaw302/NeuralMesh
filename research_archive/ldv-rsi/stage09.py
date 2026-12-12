"""Stage 09: three sequential generations, six parallel candidates each.
All 18 comparisons use a fixed family size of 18. Research population is
distinct from the accepted checkpoint. No model weight or production changes.
"""
import os,sys,json,statistics
from datetime import datetime
from pathlib import Path
import stage08 as core
from stage08 import (sha,textsha,dump,load,append,source,objectives,frontier,
                     compile_genotype,RETENTION,COMPRESSION,LAYOUT,generate,runtime,
                     RUN,COMMIT,UPSTREAM,VERIFIER_SHA,EXECUTOR_SHA,PROPOSER_SHA,BASE)

GEN=int(os.environ["GENERATION"])
assert 1<=GEN<=3
SLOTS=6
FAMILY=18
ROOT=Path("stage09")
INPUT=ROOT/f"g{GEN}-input"
OUT=ROOT/f"g{GEN}-result"
S8=Path("stage08-qualified")
core.INPUT=INPUT
core.SLOTS=SLOTS

def metric(f,o):
    from verifier import observed
    return statistics.mean(observed(o[x["name"]],x)["score"] for x in f)

def extend(pop,results,candidates,winner,g):
    # Never make a Pareto candidate an accepted checkpoint without verification.
    pop=json.loads(json.dumps(pop))
    if winner:
        for e in pop["entries"]:
            if e["status"]=="accepted_checkpoint": e["status"]="superseded"
    for item in results:
        c=next(x for x in candidates if x["slot"]==item["slot"])
        pop["entries"].append({"id":f"stage09-g{g}-"+c["slot"],"prompt":c["prompt"],
            "genotype":c["genotype"],"status":"accepted_checkpoint" if winner and winner["slot"]==c["slot"] else "research_only",
            "decision":item["decision"],"objectives":item["objectives"]})
    pop["pareto_front"]=frontier(pop["entries"])
    active=[e for e in pop["entries"] if e["status"]=="accepted_checkpoint"]
    assert len(active)==1
    pop["active_checkpoint_sha256"]=textsha(active[0]["prompt"])
    return pop

def select(results):
    winners=sorted((x for x in results if x["decision"]["verdict"]=="keep"),
                   key=lambda x:(-x["decision"]["paired"]["delta"],x["candidate_sha256"]))
    return winners[0] if winners else None

def prior():
    from verifier import verify
    f,p,o,r=core.prior()
    b=load(S8/"report.json")
    assert str(b["run"])=="48926045146" and b["commit"]=="23865fc99767265c5a3cb57696568356dc33ac80"
    assert b["qualification"]=="parallel_execution_pass" and b["peak_concurrent_evaluation_jobs"]==18
    assert b["executor_calls"]==270 and b["keeps"]==0 and b["family_size"]==18 and b["verifier_sha256"]==VERIFIER_SHA
    assert b["final_prompt"]==p and load(S8/"incumbent-outputs.json")==o
    assert sha(S8/"population.json")==b["population_sha256"]
    pop=load(S8/"population.json")
    raw=load(S8/"candidate-outputs.json")
    assert len(pop["entries"])==31 and len(raw)==18 and len(b["results"])==18
    assert pop["entries"][:13]==core.historical_population(f,p,o,r)["entries"]
    for item in b["results"]:
        slot=item["slot"]; e=next(x for x in pop["entries"] if x["id"]=="stage08-"+slot)
        assert e["status"]=="research_only" and e["prompt"]==compile_genotype(item["genotype"])
        assert textsha(e["prompt"])==item["candidate_sha256"]
        assert verify(f,o,raw[slot],family_size=18,seed=42)==item["decision"]==e["decision"]
        assert objectives(f,raw[slot])==item["objectives"]==e["objectives"]
    assert pop["pareto_front"]==frontier(pop["entries"]) and pop["active_checkpoint_sha256"]==textsha(p)
    memory_path=S8/"evolution.jsonl"
    lineage=[]
    for g in range(1,GEN):
        folder=ROOT/f"g{g}-result"
        report=load(folder/"report.json")
        assert report["run"]==RUN and report["commit"]==COMMIT and report["generation"]==g
        assert report["qualification"]=="generation_pass" and report["family_size"]==FAMILY and report["executor_calls"]==90
        assert report["previous_checkpoint_sha256"]==textsha(p)
        assert report["previous_population_sha256"]==textsha(json.dumps(pop,sort_keys=True))
        assert sha(folder/"population.json")==report["population_sha256"]
        manifest=load(folder/"manifest.json"); outputs=load(folder/"candidate-outputs.json")
        candidates=manifest["candidates"]; results=report["results"]
        assert len(candidates)==len(results)==len(outputs)==SLOTS
        used={e["genotype"] for e in pop["entries"] if e["genotype"]}
        assert len({c["genotype"] for c in candidates})==SLOTS
        for item in results:
            c=next(x for x in candidates if x["slot"]==item["slot"])
            assert c["genotype"] not in used and c["prompt"]==compile_genotype(c["genotype"])
            assert textsha(c["prompt"])==item["candidate_sha256"]
            assert verify(f,o,outputs[c["slot"]],family_size=FAMILY,seed=42)==item["decision"]
            assert objectives(f,outputs[c["slot"]])==item["objectives"]
        winner=select(results)
        assert report["accepted_candidate"]==(winner["slot"] if winner else None)
        pop=extend(pop,results,candidates,winner,g)
        assert pop==load(folder/"population.json")
        if winner:
            p=next(x["prompt"] for x in candidates if x["slot"]==winner["slot"])
            o=outputs[winner["slot"]]
        assert p==report["final_prompt"] and o==load(folder/"incumbent-outputs.json")
        assert abs(metric(f,o)-report["final_strict_score"])<1e-9
        memory_path=folder/"evolution.jsonl"
        lineage.append({"generation":g,"accepted":report["accepted_candidate"],"score":report["final_strict_score"],
                        "population":len(pop["entries"]),"calls":report["executor_calls"]})
    assert sum(e["status"]=="accepted_checkpoint" for e in pop["entries"])==1
    return f,p,o,pop,memory_path,lineage

def prepare():
    f,p,o,pop,_,lineage=prior()
    assert os.environ["MODEL_SHA"]==PROPOSER_SHA
    INPUT.mkdir(parents=True,exist_ok=True)
    (INPUT/"fixtures.json").write_bytes((BASE/"fixtures.json").read_bytes())
    (INPUT/"runtime-sha256.txt").write_bytes((BASE/"runtime-sha256.txt").read_bytes())
    dump(INPUT/"population.json",pop)
    used={e["genotype"] for e in pop["entries"] if e["genotype"]}
    remaining=[f"{a} {b} {c}" for a in RETENTION for b in COMPRESSION for c in LAYOUT if f"{a} {b} {c}" not in used]
    assert len(remaining)>=SLOTS
    # Deterministic partition, with the proposer selecting within each pool.
    pools=[remaining[i::SLOTS] for i in range(SLOTS)]
    summary=[{"g":e["genotype"],"active":e["status"]=="accepted_checkpoint",
              "pareto":e["id"] in pop["pareto_front"],
              "metrics":[round(e["objectives"][k],3) for k in ("marker_recall","rule_recall","mean_output_source_ratio","compression_failures")]}
             for e in pop["entries"] if e["genotype"]]
    active=next(e for e in pop["entries"] if e["status"]=="accepted_checkpoint")
    feedback=objectives(f,o)["per_fixture"]
    candidates=[]
    with runtime(ROOT/f"g{GEN}-proposer"):
        for i,pool in enumerate(pools):
            grammar="root ::= "+" | ".join(json.dumps(g) for g in pool)
            request=json.dumps({"generation":GEN,"accepted":active["genotype"],"population":summary,
                 "metric_order":["marker_recall","rule_recall","output_source_ratio","compression_failures"],
                 "lineage":lineage,"active_errors":feedback,"allowed":pool,"retention":RETENTION,
                 "compression":COMPRESSION,"layout":LAYOUT,
                 "objective":"Choose a new mutation to improve verbatim retention and compression; recombine strong alleles using prior results."},separators=(",",":"))
            result=generate("Choose one allowed genotype. Output only the three option IDs separated by spaces.",request,9000+100*GEN+i,.65,grammar=grammar)
            g=result["output"];assert g in pool and g not in used
            c=compile_genotype(g);slot=f"c{i:02d}"
            candidates.append({"slot":slot,"genotype":g,"prompt":c,"sha256":textsha(c),"proposal_seed":result["seed"]})
            append(ROOT/f"g{GEN}-proposer"/"calls.jsonl",{"slot":slot,"genotype":g,**result})
    assert len({c["genotype"] for c in candidates})==SLOTS
    dump(INPUT/"manifest.json",{"run":RUN,"commit":COMMIT,"generation":GEN,"family_size":SLOTS,
        "statistical_family_size":FAMILY,"fixture_sha256":sha(INPUT/"fixtures.json"),"executor_sha256":EXECUTOR_SHA,
        "incumbent_sha256":textsha(p),"population_sha256":sha(INPUT/"population.json"),"candidates":candidates})
    print("GENERATION",GEN,"PROPOSED",SLOTS,flush=True)

def evaluate(slot):
    # Reuse exactly the qualified stage08 execution and receipt implementation.
    core.evaluate(slot)
    Path("stage08-worker").rename(ROOT/f"g{GEN}-worker")

def reconcile():
    from verifier import verify
    from fusion_harness.evolution_memory import EvolutionMemory,EvolutionRecord
    f,p,o,pop,mem_path,lineage=prior()
    m=load(INPUT/"manifest.json")
    assert m["run"]==RUN and m["commit"]==COMMIT and m["generation"]==GEN
    assert m["family_size"]==SLOTS and m["statistical_family_size"]==FAMILY
    assert m["fixture_sha256"]==sha(BASE/"fixtures.json")==sha(INPUT/"fixtures.json")
    assert m["incumbent_sha256"]==textsha(p) and m["population_sha256"]==sha(INPUT/"population.json") and pop==load(INPUT/"population.json")
    assert m["executor_sha256"]==EXECUTOR_SHA
    candidates=m["candidates"]; used={e["genotype"] for e in pop["entries"] if e["genotype"]}
    assert len(candidates)==SLOTS and len({c["genotype"] for c in candidates})==SLOTS
    jobs=load(Path("source-jobs.json"))
    relevant=[j for j in jobs["jobs"] if j["name"].startswith(f"g{GEN}-eval-")]
    assert len(relevant)==SLOTS and {j["name"] for j in relevant}=={f"g{GEN}-eval-c{i:02d}" for i in range(SLOTS)}
    assert all(str(j["run_id"])==RUN and j["head_sha"]==COMMIT and j["conclusion"]=="success" and "ubuntu-24.04" in j["labels"] for j in relevant)
    assert len({j["id"] for j in relevant})==SLOTS and len({j["runner_id"] for j in relevant})==SLOTS and all(j["runner_id"]>0 for j in relevant)
    results=[];outputs={}
    for c in candidates:
        slot=c["slot"];assert c["genotype"] not in used and c["prompt"]==compile_genotype(c["genotype"]) and textsha(c["prompt"])==c["sha256"]
        folder=ROOT/f"g{GEN}-workers"/f"ldv-rsi-stage09-g{GEN}-{slot}"
        rec=load(folder/"receipt.json")
        assert rec["slot"]==slot and rec["run"]==RUN and rec["commit"]==COMMIT
        assert rec["candidate_sha256"]==c["sha256"] and rec["fixture_sha256"]==m["fixture_sha256"]
        assert rec["manifest_sha256"]==sha(INPUT/"manifest.json") and rec["model_sha256"]==EXECUTOR_SHA
        assert rec["gpu_layers"]==0 and rec["calls"]==15 and rec["calls_sha256"]==sha(folder/"calls.jsonl")
        rows=[json.loads(l) for l in (folder/"calls.jsonl").read_text().splitlines()]
        assert len(rows)==15 and [x["fixture"] for x in rows]==[x["name"] for x in f]
        for x,row in zip(f,rows):
            assert row["system_sha256"]==c["sha256"] and row["user_sha256"]==textsha(source(x))
            assert row["temperature"]==0 and row["seed"]==42 and row["tokens"]>0 and row["seconds"]>0
        y={x["fixture"]:x["output"] for x in rows};outputs[slot]=y
        results.append({"slot":slot,"genotype":c["genotype"],"candidate_sha256":c["sha256"],
             "decision":verify(f,o,y,family_size=FAMILY,seed=42),"objectives":objectives(f,y),"receipt":rec})
    assert len(outputs)==SLOTS
    winner=select(results);newpop=extend(pop,results,candidates,winner,GEN)
    finalp=next(c["prompt"] for c in candidates if c["slot"]==winner["slot"]) if winner else p
    finalo=outputs[winner["slot"]] if winner else o
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"evolution.jsonl").write_bytes(mem_path.read_bytes())
    memory=EvolutionMemory(str(OUT/"evolution.jsonl"))
    for item in results:
        memory.append(EvolutionRecord(component="compaction:prompt",rationale="Bounded multigenerational mutation",
            predicted_outcomes=["improved exact retention and compaction"],observed_outcomes=[json.dumps(item["decision"],sort_keys=True)],
            verdict="keep" if winner and winner["slot"]==item["slot"] else "rollback",
            eval_context={"stage":9,"generation":GEN,"slot":item["slot"],"family_size":FAMILY},provenance="NeuralMesh/stage09"))
    assert len(EvolutionMemory(str(OUT/"evolution.jsonl")))==len(memory)
    dump(OUT/"population.json",newpop);dump(OUT/"candidate-outputs.json",outputs)
    dump(OUT/"manifest.json",m);dump(OUT/"incumbent-outputs.json",finalo)
    (OUT/"incumbent-prompt.txt").write_text(finalp+"\n")
    dump(OUT/"source-jobs.json",{"jobs":relevant})
    report={"stage":9,"generation":GEN,"run":RUN,"commit":COMMIT,"qualification":"generation_pass",
        "family_size":FAMILY,"verifier_sha256":VERIFIER_SHA,"previous_checkpoint_sha256":textsha(p),
        "previous_population_sha256":textsha(json.dumps(pop,sort_keys=True)),"population_sha256":sha(OUT/"population.json"),
        "accepted_candidate":winner["slot"] if winner else None,"executor_calls":90,"distinct_runner_ids":SLOTS,
        "baseline_strict_score":metric(f,o),"final_strict_score":metric(f,finalo),"final_prompt":finalp,
        "population_size":len(newpop["entries"]),"pareto_front":newpop["pareto_front"],"results":results,
        "lineage":lineage}
    dump(OUT/"report.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2),flush=True)
    if GEN==3:
        history=lineage+[{"generation":GEN,"accepted":report["accepted_candidate"],"score":report["final_strict_score"],"population":len(newpop["entries"]),"calls":90}]
        final={"stage":9,"qualification":"multigenerational_execution_pass","run":RUN,"commit":COMMIT,
               "generations":3,"executor_calls":sum(x["calls"] for x in history),
               "accepted_mutations":sum(x["accepted"] is not None for x in history),
               "new_improvement_demonstrated":any(x["accepted"] is not None for x in history),
               "population_size":len(newpop["entries"]),"final_strict_score":metric(f,finalo),"lineage":history,
               "family_size":FAMILY,"limitations":["Development fixtures only","Fixed structured search space","No model weight updates","Stage 10 independent validation pending"]}
        dump(OUT/"final-report.json",final)
        print(json.dumps(final,indent=2),flush=True)

if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="prepare":prepare()
    elif mode=="evaluate":evaluate(sys.argv[2])
    elif mode=="reconcile":reconcile()
    else:raise SystemExit("unknown mode")
