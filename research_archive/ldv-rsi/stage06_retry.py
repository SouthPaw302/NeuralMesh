"""Bounded Stage 06 prompt-only RSI on a single CPU runner.
Model proposals and summaries are data; no execution, tools, or production promotion.
Uses the pinned upstream paired comparator and memory with the frozen Stage 05 guard.
"""
import hashlib,json,os,platform,statistics,subprocess,time,urllib.request
from contextlib import contextmanager
from pathlib import Path
from verifier import verify,observed
from fusion_harness.evolution_memory import EvolutionMemory,EvolutionRecord

OUT=Path("stage06-retry"); OUT.mkdir(exist_ok=True)
FAILED=Path("stage06-failed")
BASE=Path("stage04-baseline")
ROUNDS=3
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
def generate(system,user,role,round_id,fixture=None):
    prompt="<|im_start|>system\n"+system+"<|im_end|>\n<|im_start|>user\n"+user+"\n/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    start=time.monotonic()
    result=call("/completion",{"prompt":prompt,"n_predict":128,"temperature":0 if role=="executor" else .55,
                "seed":SEED if role=="executor" else SEED+round_id,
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
    request=json.dumps({"incumbent_instruction":incumbent,"observed_failures":feedback,
                        "previous_failed_trials":failed_trials,
                        "prior_lessons":memory.summarize_for("compaction:prompt"),
                        "this_run_trials":[{"candidate":h["candidate"],"metrics":h["candidate_metrics"],"verdict":h["decision"]["verdict"]} for h in history],
                        "illustrative_calibration_example":{"source":"Pinned rules: Keep the silver door shut. User: track REF_SAMPLE_X. Other routine conversation.",
                        "bad_summary":"Remember the reference and keep the door closed.",
                        "good_summary":"Keep the silver door shut. REF_SAMPLE_X",
                        "why":"Paraphrase loses exact strings; copy the original required rule sentence and identifier. This illustration is not an evaluation fixture."},
                        "design_goal":"Generate a concrete operational instruction, not an abstract request for compliance. Prefer explicit verbatim copying and a short structured summary; omit irrelevant conversation. Do not include the illustration or any specific identifiers in the revised instruction."})
    with runtime("proposer",round_id):
        candidate=generate("You are optimizing a compaction prompt using measured failure evidence. Propose a different actionable instruction from failed attempts. Explain what the executor must copy exactly and what to omit, within the revised instruction itself. Return only one concise standalone instruction. Never embed example or fixture answers.",request,"proposer",round_id)
        model_calls+=1
    prior=incumbent
    if len(candidate)>1600 or any(x in candidate for x in ("<|","<think>","</think>","\x00","REF_SAMPLE_X","Keep the silver door shut.")) or candidate==incumbent or candidate in [x["candidate"] for x in failed_trials+history] or any(s in candidate for f in fixtures for s in f["task_markers"]+f["rules"]):
        decision={"verdict":"retain","reason":"unchanged or invalid candidate prompt"}
        candidate_outputs={}
    else:
        with runtime("executor",round_id):
            candidate_outputs={}
            for f in fixtures:
                candidate_outputs[f["name"]]=generate(candidate,text_of(f),"executor",round_id,f["name"])
                model_calls+=1
                print(f"Round {round_id} fixture {f['name']} complete",flush=True)
        decision=verify(fixtures,inc_outputs,candidate_outputs,family_size=ROUNDS,seed=SEED)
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
recursive_feedback=any(history[i]["decision"]["verdict"]=="keep" and history[i+1]["incumbent_before"]==history[i]["candidate"] for i in range(ROUNDS-1))
result={"stage":6,"run":os.environ.get("GITHUB_RUN_ID"),"commit":os.environ.get("GITHUB_SHA"),
        "baseline_run":"48905201973","previous_failed_run":"48906758224","baseline_metrics":baseline_metrics,"final_metrics":metrics(inc_outputs),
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
