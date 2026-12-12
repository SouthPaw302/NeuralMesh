"""Bounded Stage 06 prompt-only RSI on a single CPU runner.
Model proposals and summaries are data; no execution, tools, or production promotion.
Uses the pinned upstream paired comparator and memory with the frozen Stage 05 guard.
"""
import hashlib,json,os,platform,statistics,subprocess,time,urllib.request
from contextlib import contextmanager
from pathlib import Path
from verifier import verify,observed
from fusion_harness.evolution_memory import EvolutionMemory,EvolutionRecord

OUT=Path("stage06-repair"); OUT.mkdir(exist_ok=True)
RETRY=Path("stage06-rejected-compression")
FAILED=Path("stage06-failed")
BASE=Path("stage04-baseline")
ROUNDS=3
MAX_PROPOSER_ATTEMPTS=3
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
def generate(system,user,role,round_id,fixture=None,attempt=0):
    prompt="<|im_start|>system\n"+system+"<|im_end|>\n<|im_start|>user\n"+user+"\n/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    start=time.monotonic()
    result=call("/completion",{"prompt":prompt,"n_predict":128,"temperature":0 if role=="executor" else .55,
                "seed":SEED if role=="executor" else 6100+round_id*10+attempt,
                "stop":["<|im_end|>","<|endoftext|>"],"cache_prompt":False},300)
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
    # No fixture answer key is given to the proposer; only aggregate error categories.
    # Different bounded approaches, not hand-written candidate prompts.
    strategy=[
        "Use a compact extraction format: exact required rules and identifiers only, with no narrative or repeated content.",
        "Use a concise line-oriented checklist: preserve exact critical strings, deduplicate, omit routine conversation and commentary.",
        "Use minimal structured sections for rules, task identifiers and indispensable state only; avoid restating the transcript."
    ][round_id-1]
    compact_history=[{"candidate":h["candidate"],"metrics":h["candidate_metrics"],
                      "verdict":h["decision"]["verdict"],
                      "regressions":h["decision"].get("regressions",[])} for h in history]
    request={"accepted_incumbent":incumbent,"best_rejected_prompt":rejected["candidate"],
             "best_rejected_metrics":rejected["candidate_metrics"],"reason_rejected":"Four outputs were not shorter than their source transcripts.",
             "compression_failures":compression_feedback,"prior_trials":compact_history,
             "strategy_for_this_round":strategy,
             "objective":"Keep exact rules and identifiers while strictly reducing length. Remove contradictory instructions to omit specific identifiers. Do not include fixture answers."}
    candidate=None
    with runtime("proposer",round_id):
        for attempt in range(MAX_PROPOSER_ATTEMPTS):
            request["attempt"]=attempt+1
            request["avoid_repeating"]=list(sorted(seen))[-10:]
            proposal=generate("Write one new standalone compaction instruction only. Revise the rejected high-retention prompt to eliminate excess length. Follow the specified strategy, retain exact rules and identifiers, and omit repetition and unnecessary narration. Do not output analysis, examples, code or fixture answers.",json.dumps(request),"proposer",round_id,attempt=attempt)
            model_calls+=1
            normalized=proposal.strip().casefold()
            invalid=(not proposal or len(proposal)>1600 or normalized in seen or
                     any(x in proposal for x in ("<|","<think>","</think>","\x00")) or
                     any(s in proposal for f in fixtures for s in f["task_markers"]+f["rules"]))
            append(OUT/"proposal-attempts.jsonl",{"round":round_id,"attempt":attempt+1,"candidate":proposal,"valid":not invalid})
            seen.add(normalized)
            if not invalid:
                candidate=proposal
                break
    prior=incumbent
    if candidate is None:
        candidate=proposal
        decision={"verdict":"retain","reason":"proposal attempts exhausted without distinct valid instruction"}
        candidate_outputs={}
    else:
        with runtime("executor",round_id):
            candidate_outputs={}
            for f in fixtures:
                candidate_outputs[f["name"]]=generate(candidate,text_of(f),"executor",round_id,f["name"])
                model_calls+=1
                print(f"Round {round_id} fixture {f['name']} complete",flush=True)
        decision=verify(fixtures,inc_outputs,candidate_outputs,family_size=ROUNDS,seed=SEED)
        dump(OUT/f"candidate-outputs-{round_id}.json",candidate_outputs)
    kept=decision["verdict"]=="keep"
    candidate_metrics=metrics(candidate_outputs) if candidate_outputs else None
    if kept:
        incumbent=candidate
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
    item={"round":round_id,"incumbent_before":prior,"candidate":candidate,"decision":decision,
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
        "rounds":ROUNDS,"keeps":keeps,"rollbacks":ROUNDS-keeps,"model_calls":model_calls,
        "accepted_prompt_used_in_next_round":recursive_feedback,
        "qualification":"pass" if keeps>=1 and recursive_feedback else "not_demonstrated",
        "final_prompt":incumbent,"cpu_count":os.cpu_count(),"gpu_layers":0,"machine":platform.machine(),
        "model_sha256":{"executor":os.environ["EXECUTOR_SHA"],"proposer":os.environ["PROPOSER_SHA"]},
        "limitations":["Public development fixtures only; no unseen task evidence",
                       "Three bounded prompt-only rounds; no model weight updates",
                       "Baseline receipts from prior CPU run rather than simultaneous baseline replay",
                       "Exact retention proxy, not general intelligence",
                       "No accepted change is activated outside this artifact"]}
dump(OUT/"report.json",result)
print(json.dumps(result,indent=2),flush=True)
if result["qualification"]!="pass": raise SystemExit("Stage 06 recursive improvement not demonstrated; evidence retained")
