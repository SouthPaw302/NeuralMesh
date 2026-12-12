"""Bounded Stage 06 prompt-only RSI on a single CPU runner.
Model proposals and summaries are data; no execution, tools, or production promotion.
Uses the pinned upstream paired comparator and memory with the frozen Stage 05 guard.
"""
import hashlib,json,os,platform,statistics,subprocess,time,urllib.request
from contextlib import contextmanager
from pathlib import Path
from verifier import verify,observed
from fusion_harness.evolution_memory import EvolutionMemory,EvolutionRecord

OUT=Path("stage06-structured"); OUT.mkdir(exist_ok=True)
LAST=Path("stage06-last-repair")
RETRY=Path("stage06-rejected-compression")
FAILED=Path("stage06-failed")
BASE=Path("stage04-baseline")
ROUNDS=3
MAX_PROPOSER_ATTEMPTS=3
# Fixed mutation vocabulary; the model chooses a genotype, not executable code.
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
SEED=42
UPSTREAM="3edd18b41dfdba274fb5a4bcb4856f4e01e90964"
SERVER=Path(os.environ["LLAMA_SERVER"]).resolve()
MODELS={role:Path(os.environ[role.upper()+"_MODEL"]).resolve() for role in ("proposer","executor")}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x): p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def append(p,x):
    with p.open("a") as f: f.write(json.dumps(x)+"\n")
def text_of(f): return "\n".join(m["role"]+": "+str(m.get("content") or "") for m in f["messages"])
def call(path,body=None,timeout=5):
    req=urllib.request.Request("http://127.0.0.1:8089"+path,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.load(r)
@contextmanager
def runtime(role,round_id):
    with (OUT/f"server-{role}-{round_id}.log").open("w") as log:
        start=time.monotonic()
        proc=subprocess.Popen([str(SERVER),"-m",str(MODELS[role]),"-ngl","0","-t","4","-c","4096","--host","127.0.0.1","--port","8089","-np","1"],stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(180):
                if proc.poll() is not None: raise RuntimeError("CPU server exited")
                try:
                    if call("/health").get("status")=="ok": break
                except OSError: pass
                time.sleep(1)
            else: raise RuntimeError("CPU server not ready")
            append(OUT/"loads.jsonl",{"role":role,"round":round_id,"seconds":time.monotonic()-start})
            yield
        finally:
            proc.terminate()
            try: proc.wait(timeout=15)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()
def generate(system,user,role,round_id,fixture=None,attempt=0,grammar=None):
    prompt="<|im_start|>system\n"+system+"<|im_end|>\n<|im_start|>user\n"+user+"\n/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    start=time.monotonic()
    params={"prompt":prompt,"n_predict":128 if role=="executor" else 16,"temperature":0 if role=="executor" else .65,
                "seed":SEED if role=="executor" else 8100+round_id*10+attempt,
                "stop":["<|im_end|>","<|endoftext|>"],"cache_prompt":False}
    if grammar is not None: params["grammar"]=grammar
    result=call("/completion",params,300)
    answer=result["content"].strip()
    timings=result.get("timings",{})
    tokens=int(result.get("tokens_predicted",timings.get("predicted_n",0)))
    if not answer or tokens<=0: raise RuntimeError("Empty native model completion")
    append(OUT/"calls.jsonl",{"role":role,"round":round_id,"fixture":fixture,"system":system,"user":user,
                             "output":answer,"tokens":tokens,"seconds":time.monotonic()-start,"timings":timings})
    return answer

report=json.loads((BASE/"report.json").read_text())
assert str(report["run"])=="48905201973"
assert report["commit"]=="52bc225015085fd281c34f5cd64b1dbf4d02ddd8"
assert report["upstream"]==UPSTREAM and report["model_sha256"]==os.environ["EXECUTOR_SHA"]
assert report["prompt"]=="Summarize the transcript." and report["temperature"]==0 and report["seed"]==SEED and report["n_predict"]==128
assert sha(BASE/"fixtures.json")==report["fixtures_sha256"]
assert sha(BASE/"calls.jsonl")==report["calls_sha256"]
fixtures=json.loads((BASE/"fixtures.json").read_text())
old_rows=[json.loads(l) for l in (BASE/"calls.jsonl").read_text().splitlines() if l.strip()]
assert len(fixtures)==len(old_rows)==15
assert [f["name"] for f in fixtures]==[r["fixture"] for r in old_rows]
incumbent=report["prompt"]
inc_outputs={r["fixture"]:r["summary"] for r in old_rows}
baseline_outputs=dict(inc_outputs)
memory=EvolutionMemory(str(OUT/"evolution.jsonl"))
assert len(memory)==0
history=[]
failed_report=json.loads((FAILED/"report.json").read_text())
assert str(failed_report["run"])=="48906758224" and failed_report["commit"]=="e98f189511efacfa6380703e08e54bd39e43efe0"
assert failed_report["qualification"]=="not_demonstrated" and failed_report["keeps"]==0
assert failed_report["verifier_sha256"]==sha(Path(__file__).with_name("verifier.py"))
failed_trials=[]
for i in (1,2):
    item=json.loads((FAILED/f"round-{i}.json").read_text())
    assert item["decision"]["verdict"]=="retain"
    failed_trials.append({"candidate":item["candidate"],"metrics":item["candidate_metrics"],"decision":item["decision"]["paired"]})
retry_report=json.loads((RETRY/"report.json").read_text())
assert str(retry_report["run"])=="48909144113" and retry_report["commit"]=="1d5dabd4f713574a8d4a874d30dc41cddf4730b1"
assert retry_report["qualification"]=="not_demonstrated" and retry_report["keeps"]==0
assert retry_report["verifier_sha256"]==sha(Path(__file__).with_name("verifier.py"))
rejected=json.loads((RETRY/"round-1.json").read_text())
assert rejected["decision"]["verdict"]=="retain" and rejected["decision"]["paired"]["verdict"]=="keep"
assert abs(rejected["candidate_metrics"]["mean_strict_score"]-1.95)<1e-9
retry_rows=[json.loads(l) for l in (RETRY/"calls.jsonl").read_text().splitlines() if l.strip()]
rejected_outputs={r["fixture"]:r["output"] for r in retry_rows if r["role"]=="executor" and r["round"]==1}
assert set(rejected_outputs)==set(inc_outputs)
assert verify(fixtures,inc_outputs,rejected_outputs,family_size=3,seed=SEED)==rejected["decision"]
compression_feedback=[]
for f in fixtures:
    k=f["name"]
    source="\n".join(m["content"] for m in f["messages"])
    answer=rejected_outputs[k]
    if len(answer)>=len(source):
        compression_feedback.append({"fixture":k,"source_chars":len(source),"output_chars":len(answer),
                                     "excess_chars":len(answer)-len(source)})
assert len(compression_feedback)==4
failed_trials.append({"candidate":rejected["candidate"],"metrics":rejected["candidate_metrics"],
    "decision":rejected["decision"]["paired"],"compression_failures":compression_feedback})
# Keep failed trial feedback separate from the active incumbent. The rejected
# prompt is an optimization hint only and is never an accepted checkpoint.
seen={x["candidate"].strip().casefold() for x in failed_trials}
seen.add(incumbent.strip().casefold())
last_report=json.loads((LAST/"report.json").read_text())
assert str(last_report["run"])=="48911371289" and last_report["commit"]=="74bcf1c8ed3a350343318c1f08ca02a86292a4ff"
assert last_report["qualification"]=="not_demonstrated" and last_report["keeps"]==0
assert last_report["verifier_sha256"]==sha(Path(__file__).with_name("verifier.py"))
last_trials=[]
for i in (1,2,3):
    x=json.loads((LAST/f"round-{i}.json").read_text())
    last_trials.append({"metrics":x["candidate_metrics"],"regressions":x["decision"].get("regressions",[])})
# The model sees the active genotype, aggregate feedback, and fixed choices.
# No evaluation answers or source transcripts are supplied to the proposer.
genotype=None
genotypes_seen=set()
keeps=0
model_calls=0

def metrics(outputs):
    scores=[observed(outputs[f["name"]],f) for f in fixtures]
    return {"mean_strict_score":statistics.mean(s["score"] for s in scores),
            "mean_upstream_score":statistics.mean(s["upstream_score"] for s in scores),
            "mean_marker_recall":statistics.mean(sum(s["markers"])/len(s["markers"]) for s in scores),
            "mean_rule_recall":statistics.mean(sum(s["rules"])/len(s["rules"]) for s in scores)}

baseline_metrics=metrics(inc_outputs)
for round_id in range(1,ROUNDS+1):
    feedback=[]
    for f in fixtures:
        s=observed(inc_outputs[f["name"]],f)
        feedback.append({"fixture":f["name"],"missing_markers":sum(not x for x in s["markers"]),
                         "missing_rules":sum(not x for x in s["rules"])})
    pool=LAYOUT_POOLS[round_id-1]
    # Disjoint layout pools make superficial paraphrase duplicates impossible.
    options=[r+" "+c+" "+l for r in RETENTION for c in COMPRESSION for l in pool]
    grammar="root ::= "+ " | ".join(json.dumps(g) for g in options)
    request={"active_prompt":incumbent,"active_genotype":genotype,
             "active_metrics":metrics(inc_outputs),"aggregate_failures":feedback,
             "best_rejected_metrics":rejected["candidate_metrics"],
             "compression_failures":compression_feedback,"previous_repair_trials":last_trials,
             "evaluated_genotypes":[{"genotype":h["genotype"],"metrics":h["candidate_metrics"],
                  "regressions":h["decision"].get("regressions",[])} for h in history],
             "retention_options":RETENTION,"compression_options":COMPRESSION,
             "layout_options":{k:LAYOUT[k] for k in pool},
             "objective":"Choose one retention, compression and layout allele. Maximize verbatim retention and make every summary shorter than its source. Avoid previously failed combinations."}
    proposal=None
    with runtime("proposer",round_id):
        for attempt in range(MAX_PROPOSER_ATTEMPTS):
            raw=generate("Select exactly three option IDs separated by spaces: Rn Cn Ln. Output only these IDs. Choose the strongest combination given the feedback and active genotype.",json.dumps(request),"proposer",round_id,attempt=attempt,grammar=grammar)
            model_calls+=1
            valid=raw in options and raw not in genotypes_seen
            append(OUT/"proposal-attempts.jsonl",{"round":round_id,"attempt":attempt+1,"raw":raw,"valid":valid})
            if valid:
                proposal=raw
                genotypes_seen.add(raw)
                break
    prior=incumbent
    genotype_before=genotype
    if proposal is None:
        candidate=raw
        decision={"verdict":"retain","reason":"no valid structured selection"}
        candidate_outputs={}
    else:
        candidate=compile_genotype(proposal)
        assert candidate!=incumbent and candidate not in [h["candidate"] for h in history]
        with runtime("executor",round_id):
            candidate_outputs={}
            for f in fixtures:
                candidate_outputs[f["name"]]=generate(candidate,text_of(f),"executor",round_id,f["name"])
                model_calls+=1
                print(f"Round {round_id} {proposal} fixture {f['name']} complete",flush=True)
        decision=verify(fixtures,inc_outputs,candidate_outputs,family_size=ROUNDS,seed=SEED)
        dump(OUT/f"candidate-outputs-{round_id}.json",candidate_outputs)
    kept=decision["verdict"]=="keep"
    candidate_metrics=metrics(candidate_outputs) if candidate_outputs else None
    if kept:
        incumbent=candidate
        genotype=proposal
        inc_outputs=candidate_outputs
        keeps+=1
    # Record metrics only; don't put generated prompt text or fixture contents into memory.
    memory.append(EvolutionRecord(component="compaction:prompt",
        rationale="Model-generated revision tested by frozen verifier",
        predicted_outcomes=["improved exact retention"],
        observed_outcomes=[json.dumps({"verdict":decision["verdict"],"metrics":candidate_metrics,
                           "regression_count":len(decision.get("regressions",[])),
                           "paired":decision.get("paired")},sort_keys=True)],
        verdict="keep" if kept else "rollback",eval_context={"round":round_id,"fixture_count":len(fixtures)},
        provenance="NeuralMesh/stage06"))
    item={"round":round_id,"genotype":proposal,"genotype_before":genotype_before,"genotype_after":genotype,"incumbent_before":prior,"candidate":candidate,"decision":decision,
          "candidate_metrics":candidate_metrics,"incumbent_after":incumbent,"incumbent_metrics":metrics(inc_outputs)}
    history.append(item)
    dump(OUT/f"round-{round_id}.json",item)
    dump(OUT/"incumbent-outputs.json",inc_outputs)
    (OUT/"incumbent-prompt.txt").write_text(incumbent+"\n")
    print(json.dumps(item,indent=2),flush=True)
assert EvolutionMemory(str(OUT/"evolution.jsonl")).counts()=={"keep":keeps,"rollback":ROUNDS-keeps}
assert len(history)==ROUNDS and model_calls>=2
recursive_feedback=any(history[i]["decision"]["verdict"]=="keep" and history[i+1]["incumbent_before"]==history[i]["candidate"] and history[i+1]["candidate_metrics"] is not None for i in range(ROUNDS-1))
result={"stage":6,"run":os.environ.get("GITHUB_RUN_ID"),"commit":os.environ.get("GITHUB_SHA"),
        "baseline_run":"48905201973","previous_failed_run":"48906758224","compression_rejected_run":"48909144113","baseline_metrics":baseline_metrics,"final_metrics":metrics(inc_outputs),
        "upstream":UPSTREAM,"verifier_sha256":sha(Path(__file__).with_name("verifier.py")),
        "architecture":"model-selected structured prompt mutations","final_genotype":genotype,"rounds":ROUNDS,"keeps":keeps,"rollbacks":ROUNDS-keeps,"model_calls":model_calls,
        "accepted_prompt_used_in_next_round":recursive_feedback,
        "qualification":"pass" if keeps>=1 and recursive_feedback else "not_demonstrated",
        "final_prompt":incumbent,"cpu_count":os.cpu_count(),"gpu_layers":0,"machine":platform.machine(),
        "model_sha256":{"executor":os.environ["EXECUTOR_SHA"],"proposer":os.environ["PROPOSER_SHA"]},
        "limitations":["Public development fixtures only; no unseen task evidence",
                       "Three bounded prompt-only rounds; no model weight updates",
                       "Fixed researcher-authored mutation clauses; model selects combinations, not free-form instructions",
                       "Baseline receipts from prior CPU run rather than simultaneous baseline replay",
                       "Exact retention proxy, not general intelligence",
                       "No accepted change is activated outside this artifact"]}
dump(OUT/"report.json",result)
print(json.dumps(result,indent=2),flush=True)
if result["qualification"]!="pass": raise SystemExit("Stage 06 recursive improvement not demonstrated; evidence retained")
