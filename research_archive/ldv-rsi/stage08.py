"""Stage 08: bounded 20-job prompt-only RSI generation.
Coordinator selects 18 structured candidates; 18 CPU jobs produce raw summaries;
a separate trusted job computes the frozen verifier decisions. No code execution
from model outputs, write credentials, automatic promotion, or external inference.
"""
import hashlib,json,os,platform,statistics,subprocess,sys,time,urllib.request
from contextlib import contextmanager
from pathlib import Path

RUN=os.environ["GITHUB_RUN_ID"]
COMMIT=os.environ["GITHUB_SHA"]
STAGE07=Path("stage07-qualified")
UPSTREAM="3edd18b41dfdba274fb5a4bcb4856f4e01e90964"
VERIFIER_SHA="90340edd8a0f2d081857f583514df10e879b30e223fc15a22968535b51ff2a4a"
EXECUTOR_SHA="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
PROPOSER_SHA="d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785"
SLOTS=18
BASE=Path("stage04-baseline")
PREV=Path("stage06-evidence")
INPUT=Path("stage08-input")
REJECTED=Path("stage06-rejected-compression")
RETENTION={
    "R1":"Copy every required rule verbatim, including punctuation, and every task identifier exactly as written.",
    "R2":"Extract all pinned rule sentences word for word without paraphrasing. Preserve every task identifier character for character.",
    "R3":"Verbatim copying is mandatory for all required rules and task identifiers. Never abbreviate or omit these items."}
COMPRESSION={
    "C1":"Output only the required rules, identifiers, and indispensable unresolved state. Omit all other narration, explanations, and repeated content.",
    "C2":"Deduplicate required items, discard routine conversation, and keep other state to a few words only when essential. Aim for less than half the source length.",
    "C3":"Use extractive compaction, not a narrative summary. Do not repeat dialogue, introductions, or background. If space is tight, remove optional state before required items."}
LAYOUT={
    "L1":"Place each retained rule on one line; put identifiers on one separate line. No headings or commentary.",
    "L2":"Use two compact lines: Rules and IDs. Add a short state line only if indispensable.",
    "L3":"Return a terse semicolon-separated list of distinct required items, followed only by essential pending state.",
    "L4":"Use a minimal bullet list, one entry per rule or identifier; no duplicated prose.",
    "L5":"Group exact rules first, then a space-separated list of identifiers. Omit optional headings.",
    "L6":"Output a compact plain-text record containing verbatim rules, exact identifiers, and only indispensable state."}
LAYOUT_POOLS=[("L1","L2"),("L3","L4"),("L5","L6")]
def compile_genotype(g):
    r,c,l=g.split(" ")
    return "Compact the transcript. "+RETENTION[r]+" "+COMPRESSION[c]+" "+LAYOUT[l]


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def textsha(x): return hashlib.sha256(x.encode()).hexdigest()
def dump(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def load(p): return json.loads(p.read_text())
def append(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("a") as f: f.write(json.dumps(x)+"\n")
def source(f): return "\n".join(m["role"]+": "+str(m.get("content") or "") for m in f["messages"])
def valid_prompt(p):
    return isinstance(p,str) and 0<len(p)<=1600 and not any(s in p for s in ("<|","<think>","</think>","\x00"))
def call(path,body=None,timeout=5):
    req=urllib.request.Request("http://127.0.0.1:8089"+path,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.load(r)

@contextmanager
def runtime(out):
    out.mkdir(parents=True,exist_ok=True)
    with (out/"server.log").open("w") as log:
        start=time.monotonic()
        proc=subprocess.Popen([os.environ["LLAMA_SERVER"],"-m",os.environ["MODEL_PATH"],"-ngl","0","-t","4","-c","4096","--host","127.0.0.1","--port","8089","-np","1"],stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(180):
                if proc.poll() is not None: raise RuntimeError("CPU server exited")
                try:
                    if call("/health").get("status")=="ok": break
                except OSError: pass
                time.sleep(1)
            else: raise RuntimeError("CPU server not ready")
            dump(out/"load.json",{"seconds":time.monotonic()-start,"model":os.environ["MODEL_SHA"],"machine":platform.machine(),"cpu_count":os.cpu_count(),"gpu_layers":0})
            yield
        finally:
            proc.terminate()
            try: proc.wait(timeout=15)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()

def generate(system,user,seed,temp,grammar=None):
    prompt="<|im_start|>system\n"+system+"<|im_end|>\n<|im_start|>user\n"+user+"\n/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    start=time.monotonic()
    params={"prompt":prompt,"n_predict":16 if grammar else 128,"temperature":temp,"seed":seed,"stop":["<|im_end|>","<|endoftext|>"],"cache_prompt":False}
    if grammar: params["grammar"]=grammar
    result=call("/completion",params,300)
    text=result["content"].strip()
    timings=result.get("timings",{})
    tokens=int(result.get("tokens_predicted",timings.get("predicted_n",0)))
    if not text or tokens<=0: raise RuntimeError("Empty native completion")
    return {"output":text,"tokens":tokens,"seconds":time.monotonic()-start,"timings":timings,"seed":seed,"temperature":temp,"system_sha256":textsha(system),"user_sha256":textsha(user)}

def stage06_prior():
    from verifier import observed
    assert sha(Path(__file__).with_name("verifier.py"))==VERIFIER_SHA
    b=load(BASE/"report.json")
    assert str(b["run"])=="48905201973" and b["commit"]=="52bc225015085fd281c34f5cd64b1dbf4d02ddd8"
    assert b["upstream"]==UPSTREAM and b["model_sha256"]==EXECUTOR_SHA
    assert b["prompt"]=="Summarize the transcript." and b["temperature"]==0 and b["seed"]==42 and b["n_predict"]==128
    assert sha(BASE/"fixtures.json")==b["fixtures_sha256"] and sha(BASE/"calls.jsonl")==b["calls_sha256"]
    r=load(PREV/"report.json")
    assert str(r["run"])=="48916606397" and r["commit"]=="54f783eeb32e201f775efdf5c8e17f90b88fc325"
    assert r["qualification"]=="pass" and r["keeps"]>=1 and r["accepted_prompt_used_in_next_round"]
    assert r["upstream"]==UPSTREAM and r["verifier_sha256"]==VERIFIER_SHA
    assert r["model_sha256"]=={"executor":EXECUTOR_SHA,"proposer":PROPOSER_SHA}
    p=r["final_prompt"]
    assert valid_prompt(p) and (PREV/"incumbent-prompt.txt").read_text()==p+"\n"
    f=load(BASE/"fixtures.json"); o=load(PREV/"incumbent-outputs.json")
    assert len(f)==15 and len(o)==15 and set(o)=={x["name"] for x in f}
    scores=[observed(o[x["name"]],x) for x in f]
    assert abs(statistics.mean(x["score"] for x in scores)-r["final_metrics"]["mean_strict_score"])<1e-9
    # Recompute the sequential qualification from the original raw outputs.
    from verifier import verify
    raw=[json.loads(l) for l in (BASE/"calls.jsonl").read_text().splitlines() if l.strip()]
    active={x["fixture"]:x["summary"] for x in raw}
    active_prompt=b["prompt"]; accepted_genotype=None; keeps=0; recursive=False
    for i in range(1,4):
        item=load(PREV/f"round-{i}.json")
        assert item["incumbent_before"]==active_prompt and item["candidate"]==compile_genotype(item["genotype"])
        candidate=load(PREV/f"candidate-outputs-{i}.json")
        if keeps: recursive=True
        assert verify(f,active,candidate,family_size=3,seed=42)==item["decision"]
        if item["decision"]["verdict"]=="keep":
            active=candidate;active_prompt=item["candidate"];accepted_genotype=item["genotype"];keeps+=1
        assert item["incumbent_after"]==active_prompt
    assert recursive and keeps==r["keeps"] and active==o and active_prompt==p and accepted_genotype==r["final_genotype"]
    return f,p,o,r

def objectives(f,outputs):
    from verifier import observed
    rows=[]
    for x in f:
        k=x["name"]; s=observed(outputs[k],x)
        n=len("\n".join(m["content"] for m in x["messages"]))
        rows.append({"fixture":k,"marker_recall":sum(s["markers"])/len(s["markers"]),
                     "rule_recall":sum(s["rules"])/len(s["rules"]),
                     "output_source_ratio":len(outputs[k])/n,"compacted":len(outputs[k])<n})
    return {"marker_recall":statistics.mean(x["marker_recall"] for x in rows),
            "rule_recall":statistics.mean(x["rule_recall"] for x in rows),
            "mean_output_source_ratio":statistics.mean(x["output_source_ratio"] for x in rows),
            "compression_failures":sum(not x["compacted"] for x in rows),"per_fixture":rows}

def frontier(entries):
    def vec(e):
        x=e["objectives"]
        return (x["marker_recall"],x["rule_recall"],-x["mean_output_source_ratio"],-x["compression_failures"])
    def dominates(a,b):
        return all(x>=y for x,y in zip(vec(a),vec(b))) and any(x>y for x,y in zip(vec(a),vec(b)))
    return [e["id"] for e in entries if not any(dominates(a,e) for a in entries if a["id"]!=e["id"])]

def initial_population(f,p,o,r):
    from verifier import verify
    raw=[json.loads(l) for l in (BASE/"calls.jsonl").read_text().splitlines() if l.strip()]
    baseline={x["fixture"]:x["summary"] for x in raw}
    entries=[{"id":"stage04-baseline","prompt":"Summarize the transcript.","genotype":None,"status":"superseded","objectives":objectives(f,baseline)}]
    for i in range(1,4):
        x=load(PREV/f"round-{i}.json")
        y=load(PREV/f"candidate-outputs-{i}.json")
        entries.append({"id":f"stage06-round-{i}","prompt":x["candidate"],"genotype":x["genotype"],
                        "status":"accepted_checkpoint" if x["candidate"]==p else "research_only",
                        "decision":x["decision"],"objectives":objectives(f,y)})
    rr=load(REJECTED/"report.json")
    assert str(rr["run"])=="48909144113" and rr["commit"]=="1d5dabd4f713574a8d4a874d30dc41cddf4730b1"
    x=load(REJECTED/"round-1.json")
    y={v["fixture"]:v["output"] for v in map(json.loads,(REJECTED/"calls.jsonl").read_text().splitlines()) if v["role"]=="executor" and v["round"]==1}
    assert verify(f,baseline,y,family_size=3,seed=42)==x["decision"] and x["decision"]["verdict"]=="retain"
    entries.append({"id":"stage06-high-retention-rejected","prompt":x["candidate"],"genotype":None,"status":"research_only",
                    "decision":x["decision"],"objectives":objectives(f,y)})
    return {"entries":entries,"pareto_front":frontier(entries),"active_checkpoint_sha256":textsha(p)}

def prior():
    from verifier import verify,observed
    f,p,o,r=stage06_prior()
    prev=load(STAGE07/"report.json")
    assert str(prev["run"])=="48921129469" and prev["commit"]=="154a3c0a5203b33c4ff3a25425a536bc1bb24432"
    assert str(prev["reconciliation_run"])=="48925708865" and prev["reconciliation_commit"]=="91c4bc186b4eceb41b8f3c27458ef62405fca248"
    assert prev["qualification"]=="parallel_execution_pass" and prev["distinct_github_runner_ids"]==8 and prev["executor_calls"]==120
    assert prev["family_size"]==8 and prev["verifier_sha256"]==VERIFIER_SHA and prev["keeps"]==0
    assert prev["final_prompt"]==p and prev["final_genotype"]==r["final_genotype"]
    assert load(STAGE07/"incumbent-outputs.json")==o and (STAGE07/"incumbent-prompt.txt").read_text()==p+"\n"
    assert abs(prev["final_strict_score"]-statistics.mean(observed(o[x["name"]],x)["score"] for x in f))<1e-9
    assert sha(STAGE07/"population.json")==prev["population_sha256"]
    pop=load(STAGE07/"population.json")
    raw=load(STAGE07/"candidate-outputs.json")
    assert len(raw)==8 and len(prev["results"])==8 and len(pop["entries"])==13
    initial=initial_population(f,p,o,r)
    assert pop["entries"][:len(initial["entries"])]==initial["entries"]
    for item in prev["results"]:
        slot=item["slot"]
        matches=[e for e in pop["entries"] if e["id"]=="stage07-"+slot]
        assert len(matches)==1 and matches[0]["status"]=="research_only"
        e=matches[0]
        assert e["prompt"]==compile_genotype(item["genotype"]) and textsha(e["prompt"])==item["candidate_sha256"]
        assert verify(f,o,raw[slot],family_size=8,seed=42)==item["decision"]==e["decision"]
        assert objectives(f,raw[slot])==item["objectives"]==e["objectives"]
    assert pop["pareto_front"]==frontier(pop["entries"]) and pop["active_checkpoint_sha256"]==textsha(p)
    assert sum(e["status"]=="accepted_checkpoint" for e in pop["entries"])==1
    assert len({e["id"] for e in pop["entries"]})==13
    return f,p,o,prev

def historical_population(f,p,o,r):
    # prior() independently replays the saved decisions and validates this archive.
    return load(STAGE07/"population.json")

def prepare():
    from verifier import observed
    from fusion_harness.evolution_memory import EvolutionMemory
    f,p,o,r=prior()
    assert os.environ["MODEL_SHA"]==PROPOSER_SHA
    INPUT.mkdir(exist_ok=True)
    (INPUT/"fixtures.json").write_bytes((BASE/"fixtures.json").read_bytes())
    (INPUT/"runtime-sha256.txt").write_bytes((BASE/"runtime-sha256.txt").read_bytes())
    feedback=[]
    for x in f:
        s=observed(o[x["name"]],x)
        feedback.append({"fixture":x["name"],"missing_markers":sum(not v for v in s["markers"]),"missing_rules":sum(not v for v in s["rules"])})
    mem=EvolutionMemory(str(STAGE07/"evolution.jsonl"))
    assert mem.counts()=={"keep":1,"rollback":10}
    population=historical_population(f,p,o,r)
    dump(INPUT/"population.json",population)
    used={x["genotype"] for x in population["entries"] if x["genotype"]}
    options=[f"{a} {b} {c}" for a in RETENTION for b in COMPRESSION for c in LAYOUT if f"{a} {b} {c}" not in used]
    # Partition the untested search space into disjoint mutation families.
    # Two strong parent layouts are preserved in separate pools; remaining
    # pools explore alternate retention/compression alleles and layouts.
    pools=[]
    for l in LAYOUT:
        pool=[g for g in options if g.endswith(" "+l)]
        pools.append(pool)
    # Split remaining untested genotypes into 18 disjoint selection slots.
    for _ in range(SLOTS-len(pools)):
        i=max(range(len(pools)),key=lambda j:len(pools[j]))
        pool=pools[i]
        pools[i]=pool[::2];pools.append(pool[1::2])
    assert len(pools)==SLOTS and all(pools) and len(set(g for pool in pools for g in pool))==len(options)
    summary=[{"id":x["id"],"g":x["genotype"],"status":x["status"],
              "objectives":[round(x["objectives"][k],4) for k in ("marker_recall","rule_recall","mean_output_source_ratio","compression_failures")],
              "pareto":x["id"] in population["pareto_front"]} for x in population["entries"]]
    candidates=[];seen={p}
    with runtime(Path("stage08-proposer")):
        for i,pool in enumerate(pools):
            slot=f"c{i:02d}"
            grammar="root ::= "+" | ".join(json.dumps(g) for g in pool)
            request=json.dumps({"accepted_genotype":r["final_genotype"],"population":summary,"objective_columns":["marker_recall","rule_recall","output_source_ratio","compression_failures"],
                 "failure_feedback":feedback,"retention":RETENTION,"compression":COMPRESSION,
                 "layout":LAYOUT,"allowed_genotypes":pool,
                 "objective":"Reflect on failed retention and compression tradeoffs; recombine useful alleles and select a distinct untested genotype. Preserve every required rule and ID verbatim while making all outputs shorter than source."})
            result=generate("Choose exactly one allowed genotype, three option IDs separated by spaces. Return only the IDs.",request,800+i,.65,grammar=grammar)
            g=result["output"];assert g in pool
            candidate=compile_genotype(g)
            assert valid_prompt(candidate) and candidate not in seen
            seen.add(candidate)
            append(Path("stage08-proposer/calls.jsonl"),{"slot":slot,"genotype":g,**result})
            candidates.append({"slot":slot,"genotype":g,"prompt":candidate,"sha256":textsha(candidate),"proposal_seed":result["seed"]})
    dump(INPUT/"manifest.json",{"run":RUN,"commit":COMMIT,"family_size":SLOTS,"upstream":UPSTREAM,
         "verifier_sha256":VERIFIER_SHA,"proposer_sha256":PROPOSER_SHA,"executor_sha256":EXECUTOR_SHA,
         "fixture_sha256":sha(INPUT/"fixtures.json"),"incumbent_sha256":textsha(p),
         "previous_run":str(r["run"]),"population_sha256":sha(INPUT/"population.json"),"candidates":candidates})
    print("PROPOSED",len(candidates),"distinct model-selected genotypes",flush=True)

def evaluate(slot):
    assert os.environ["MODEL_SHA"]==EXECUTOR_SHA
    m=load(INPUT/"manifest.json"); f=load(INPUT/"fixtures.json")
    assert m["run"]==RUN and m["commit"]==COMMIT and m["family_size"]==SLOTS
    assert m["executor_sha256"]==EXECUTOR_SHA and m["fixture_sha256"]==sha(INPUT/"fixtures.json") and len(f)==15
    candidates=[x for x in m["candidates"] if x["slot"]==slot]
    assert len(candidates)==1
    c=candidates[0]; p=c["prompt"]
    assert valid_prompt(p) and textsha(p)==c["sha256"]
    out=Path("stage08-worker")
    rows=[]
    with runtime(out):
        for x in f:
            result=generate(p,source(x),42,0)
            row={"fixture":x["name"],**result}
            rows.append(row);append(out/"calls.jsonl",row)
            print(slot,x["name"],"complete",flush=True)
    dump(out/"receipt.json",{"run":RUN,"commit":COMMIT,"slot":slot,"candidate_sha256":c["sha256"],
         "fixture_sha256":m["fixture_sha256"],"manifest_sha256":sha(INPUT/"manifest.json"),
         "model_sha256":EXECUTOR_SHA,"calls_sha256":sha(out/"calls.jsonl"),"calls":len(rows),
         "hostname":platform.node(),"runner_name":os.environ.get("RUNNER_NAME"),"cpu_count":os.cpu_count(),
         "gpu_layers":0,"total_inference_seconds":sum(x["seconds"] for x in rows)})
    print("RECEIPT",slot,len(rows),flush=True)

def reconcile():
    from verifier import verify,observed
    from fusion_harness.evolution_memory import EvolutionMemory,EvolutionRecord
    f,p,o,r=prior()
    m=load(INPUT/"manifest.json")
    assert m["run"]==RUN and m["commit"]==COMMIT and m["previous_run"]==str(r["run"])
    assert m["family_size"]==SLOTS and m["upstream"]==UPSTREAM and m["verifier_sha256"]==VERIFIER_SHA
    assert m["fixture_sha256"]==sha(BASE/"fixtures.json")==sha(INPUT/"fixtures.json")
    assert m["incumbent_sha256"]==textsha(p) and m["proposer_sha256"]==PROPOSER_SHA and m["executor_sha256"]==EXECUTOR_SHA
    assert len(m["candidates"])==SLOTS and len({x["sha256"] for x in m["candidates"]})==SLOTS
    population=historical_population(f,p,o,r)
    assert m["population_sha256"]==sha(INPUT/"population.json") and load(INPUT/"population.json")==population
    assert len({c["genotype"] for c in m["candidates"]})==SLOTS
    assert all(c["prompt"]==compile_genotype(c["genotype"]) for c in m["candidates"])
    from datetime import datetime
    evidence=load(Path("source-jobs.json"))
    jobs=[j for j in evidence["jobs"] if j["name"].startswith("candidate (")]
    expected={f"candidate (c{i:02d})" for i in range(SLOTS)}
    assert len(jobs)==SLOTS and {j["name"] for j in jobs}==expected
    assert all(str(j["run_id"])==RUN and j["head_sha"]==COMMIT and j["conclusion"]=="success" and j["status"]=="completed" and "ubuntu-24.04" in j["labels"] for j in jobs)
    assert len({j["id"] for j in jobs})==SLOTS and len({j["runner_id"] for j in jobs})==SLOTS and all(j["runner_id"]>0 for j in jobs)
    latest_start=max(datetime.fromisoformat(j["started_at"].replace("Z","+00:00")) for j in jobs)
    earliest_end=min(datetime.fromisoformat(j["completed_at"].replace("Z","+00:00")) for j in jobs)
    overlap=(earliest_end-latest_start).total_seconds()
    # Record actual scheduler concurrency without discarding valid inference if jobs queue.
    events=sorted([(datetime.fromisoformat(j["started_at"].replace("Z","+00:00")),1) for j in jobs]+[(datetime.fromisoformat(j["completed_at"].replace("Z","+00:00")),-1) for j in jobs],key=lambda x:(x[0],x[1]))
    peak=0; active_jobs=0
    for _,delta in events:
        active_jobs+=delta;peak=max(peak,active_jobs)
    assert active_jobs==0
    overlap=max(0,overlap)
    results=[]; outputs={};hosts=set()
    for c in m["candidates"]:
        slot=c["slot"];assert slot in {f"c{i:02d}" for i in range(SLOTS)}
        assert valid_prompt(c["prompt"]) and textsha(c["prompt"])==c["sha256"] and c["sha256"]!=textsha(p)
        folder=Path("stage08-workers")/("ldv-rsi-stage08-"+slot)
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
        hosts.add(rec["hostname"])
        candidate={x["fixture"]:x["output"] for x in rows}
        decision=verify(f,o,candidate,family_size=SLOTS,seed=42)
        outputs[slot]=candidate
        results.append({"slot":slot,"genotype":c["genotype"],"candidate_sha256":c["sha256"],"decision":decision,"receipt":rec,"objectives":objectives(f,candidate)})
    assert len({x["slot"] for x in results})==SLOTS
    # GitHub job IDs and runner IDs establish concurrency; guest hostnames can repeat.
    winners=sorted((x for x in results if x["decision"]["verdict"]=="keep"),key=lambda x:(-x["decision"]["paired"]["delta"],x["candidate_sha256"]))
    winner=winners[0] if winners else None
    final_prompt=next(c["prompt"] for c in m["candidates"] if c["slot"]==winner["slot"]) if winner else p
    final_outputs=outputs[winner["slot"]] if winner else o
    out=Path("stage08-result");out.mkdir(exist_ok=True)
    (out/"evolution.jsonl").write_bytes((STAGE07/"evolution.jsonl").read_bytes())
    memory=EvolutionMemory(str(out/"evolution.jsonl"))
    for item in results:
        selected=winner is not None and item["slot"]==winner["slot"]
        memory.append(EvolutionRecord(component="compaction:prompt",rationale="Bounded distributed candidate comparison",
             predicted_outcomes=["improved exact retention"],observed_outcomes=[json.dumps(item["decision"],sort_keys=True)],
             verdict="keep" if selected else "rollback",eval_context={"stage":8,"slot":item["slot"],"family_size":SLOTS},
             provenance="NeuralMesh/stage08"))
    assert len(EvolutionMemory(str(out/"evolution.jsonl")))==len(memory)
    # Preserve all evaluated candidates as research data, not active checkpoints.
    if winner:
        for entry in population["entries"]:
            if entry["status"]=="accepted_checkpoint": entry["status"]="superseded"
    for item in results:
        c=next(x for x in m["candidates"] if x["slot"]==item["slot"])
        population["entries"].append({"id":"stage08-"+item["slot"],"prompt":c["prompt"],"genotype":c["genotype"],
            "status":"accepted_checkpoint" if winner and winner["slot"]==item["slot"] else "research_only",
            "decision":item["decision"],"objectives":item["objectives"]})
    population["pareto_front"]=frontier(population["entries"])
    population["active_checkpoint_sha256"]=textsha(final_prompt)
    dump(out/"population.json",population)
    dump(out/"candidate-outputs.json",outputs)
    assert sum(e["status"]=="accepted_checkpoint" for e in population["entries"])==1
    (out/"incumbent-prompt.txt").write_text(final_prompt+"\n")
    dump(out/"incumbent-outputs.json",final_outputs)
    def metric(o): return statistics.mean(observed(o[x["name"]],x)["score"] for x in f)
    report={"stage":8,"qualification":"parallel_execution_pass" if peak==SLOTS else "execution_pass_concurrency_partial","run":RUN,"commit":COMMIT,"previous_run":str(r["run"]),
            "previous_reconciliation_run":str(r["reconciliation_run"]),"peak_concurrent_evaluation_jobs":peak,
            "candidate_workers":SLOTS,"distinct_worker_hosts":len(hosts),"distinct_github_runner_ids":len({j["runner_id"] for j in jobs}),"concurrent_overlap_seconds":overlap,"executor_calls":sum(x["receipt"]["calls"] for x in results),
            "candidate_count":len(results),"eligible_candidates":len(winners),"accepted_candidate":winner["slot"] if winner else None,
            "keeps":int(winner is not None),"baseline_strict_score":metric(o),"final_strict_score":metric(final_outputs),
            "family_size":SLOTS,"verifier_sha256":VERIFIER_SHA,"results":results,
            "population_size":len(population["entries"]),"pareto_front":population["pareto_front"],
            "final_prompt":final_prompt,"final_genotype":winner["genotype"] if winner else r["final_genotype"],
            "population_sha256":sha(out/"population.json"),"improvement_demonstrated":winner is not None,
            "limitations":["Public development fixtures; no independent holdout","Parallel execution is distinct from new improvement; zero keeps is a valid outcome","Prompt-only, no model weight change","No production activation"]}
    dump(out/"source-jobs.json",evidence)
    dump(out/"report.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2),flush=True)
    if peak!=SLOTS: raise SystemExit("All evaluations reconciled; full simultaneous concurrency not demonstrated")

if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="prepare": prepare()
    elif mode=="evaluate": evaluate(sys.argv[2])
    elif mode=="reconcile": reconcile()
    else: raise SystemExit("unknown mode")
