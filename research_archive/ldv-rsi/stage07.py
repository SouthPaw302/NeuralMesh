"""Stage 07: bounded 10-runner prompt-only RSI generation.
Coordinator generates eight text candidates; eight CPU jobs produce raw summaries;
a separate trusted job computes the frozen verifier decisions. No code execution
from model outputs, write credentials, automatic promotion, or external inference.
"""
import hashlib,json,os,platform,statistics,subprocess,sys,time,urllib.request
from contextlib import contextmanager
from pathlib import Path

RUN=os.environ["GITHUB_RUN_ID"]
COMMIT=os.environ["GITHUB_SHA"]
UPSTREAM="3edd18b41dfdba274fb5a4bcb4856f4e01e90964"
VERIFIER_SHA="90340edd8a0f2d081857f583514df10e879b30e223fc15a22968535b51ff2a4a"
EXECUTOR_SHA="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
PROPOSER_SHA="d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785"
SLOTS=8
BASE=Path("stage04-baseline")
PREV=Path("stage06-evidence")
INPUT=Path("stage07-input")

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

def generate(system,user,seed,temp):
    prompt="<|im_start|>system\n"+system+"<|im_end|>\n<|im_start|>user\n"+user+"\n/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    start=time.monotonic()
    result=call("/completion",{"prompt":prompt,"n_predict":128,"temperature":temp,"seed":seed,"stop":["<|im_end|>","<|endoftext|>"],"cache_prompt":False},300)
    text=result["content"].strip()
    timings=result.get("timings",{})
    tokens=int(result.get("tokens_predicted",timings.get("predicted_n",0)))
    if not text or tokens<=0: raise RuntimeError("Empty native completion")
    return {"output":text,"tokens":tokens,"seconds":time.monotonic()-start,"timings":timings,"seed":seed,"temperature":temp,"system_sha256":textsha(system),"user_sha256":textsha(user)}

def prior():
    from verifier import observed
    assert sha(Path(__file__).with_name("verifier.py"))==VERIFIER_SHA
    b=load(BASE/"report.json")
    assert str(b["run"])=="48905201973" and b["commit"]=="52bc225015085fd281c34f5cd64b1dbf4d02ddd8"
    assert b["upstream"]==UPSTREAM and b["model_sha256"]==EXECUTOR_SHA
    assert b["prompt"]=="Summarize the transcript." and b["temperature"]==0 and b["seed"]==42 and b["n_predict"]==128
    assert sha(BASE/"fixtures.json")==b["fixtures_sha256"] and sha(BASE/"calls.jsonl")==b["calls_sha256"]
    r=load(PREV/"report.json")
    assert str(r["run"])=="48906758224" and r["commit"]=="e98f189511efacfa6380703e08e54bd39e43efe0"
    assert r["qualification"]=="pass" and r["keeps"]>=1 and r["accepted_prompt_used_in_next_round"]
    assert r["upstream"]==UPSTREAM and r["verifier_sha256"]==VERIFIER_SHA
    assert r["model_sha256"]=={"executor":EXECUTOR_SHA,"proposer":PROPOSER_SHA}
    p=r["final_prompt"]
    assert valid_prompt(p) and (PREV/"incumbent-prompt.txt").read_text()==p+"\n"
    f=load(BASE/"fixtures.json"); o=load(PREV/"incumbent-outputs.json")
    assert len(f)==15 and len(o)==15 and set(o)=={x["name"] for x in f}
    scores=[observed(o[x["name"]],x) for x in f]
    assert abs(statistics.mean(x["score"] for x in scores)-r["final_metrics"]["mean_strict_score"])<1e-9
    return f,p,o,r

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
    mem=EvolutionMemory(str(PREV/"evolution.jsonl"))
    assert mem.counts()=={"keep":r["keeps"],"rollback":r["rollbacks"]}
    strategies=["prioritize exact retention","concise explicit instructions","clear output structure","preserve constraints before general notes","retain task identifiers without paraphrase","remove irrelevant background","check completeness before output","balance retention and compactness"]
    candidates=[]; seen={p}
    with runtime(Path("stage07-proposer")):
        for i,strategy in enumerate(strategies):
            slot=f"c{i:02d}"
            for attempt in range(3):
                request=json.dumps({"incumbent_instruction":p,"observed_failures":feedback,"prior_lessons":mem.summarize_for("compaction:prompt"),"variation":strategy,"attempt":attempt+1})
                result=generate("Return only one concise revised transcript compaction instruction. Preserve required rules and task identifiers exactly while compressing. Do not include individual fixture answers or code.",request,700+i*3+attempt,.65)
                candidate=result["output"]
                append(Path("stage07-proposer/calls.jsonl"),{"slot":slot,"attempt":attempt+1,**result})
                if valid_prompt(candidate) and candidate not in seen: break
            else: raise RuntimeError("No unique valid model proposal for "+slot)
            seen.add(candidate)
            candidates.append({"slot":slot,"prompt":candidate,"sha256":textsha(candidate),"proposal_seed":result["seed"]})
    dump(INPUT/"manifest.json",{"run":RUN,"commit":COMMIT,"family_size":SLOTS,"upstream":UPSTREAM,
         "verifier_sha256":VERIFIER_SHA,"proposer_sha256":PROPOSER_SHA,"executor_sha256":EXECUTOR_SHA,
         "fixture_sha256":sha(INPUT/"fixtures.json"),"incumbent_sha256":textsha(p),
         "previous_run":str(r["run"]),"candidates":candidates})
    print("PROPOSED",len(candidates),"distinct raw model prompts",flush=True)

def evaluate(slot):
    assert os.environ["MODEL_SHA"]==EXECUTOR_SHA
    m=load(INPUT/"manifest.json"); f=load(INPUT/"fixtures.json")
    assert m["run"]==RUN and m["commit"]==COMMIT and m["family_size"]==SLOTS
    assert m["executor_sha256"]==EXECUTOR_SHA and m["fixture_sha256"]==sha(INPUT/"fixtures.json") and len(f)==15
    candidates=[x for x in m["candidates"] if x["slot"]==slot]
    assert len(candidates)==1
    c=candidates[0]; p=c["prompt"]
    assert valid_prompt(p) and textsha(p)==c["sha256"]
    out=Path("stage07-worker")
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
    results=[]; outputs={};hosts=set()
    for c in m["candidates"]:
        slot=c["slot"];assert slot in {f"c{i:02d}" for i in range(SLOTS)}
        assert valid_prompt(c["prompt"]) and textsha(c["prompt"])==c["sha256"] and c["sha256"]!=textsha(p)
        folder=Path("stage07-workers")/("ldv-rsi-stage07-"+slot)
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
        results.append({"slot":slot,"candidate_sha256":c["sha256"],"decision":decision,"receipt":rec})
    assert len({x["slot"] for x in results})==SLOTS and len(hosts)==SLOTS
    winners=sorted((x for x in results if x["decision"]["verdict"]=="keep"),key=lambda x:(-x["decision"]["paired"]["delta"],x["candidate_sha256"]))
    winner=winners[0] if winners else None
    final_prompt=next(c["prompt"] for c in m["candidates"] if c["slot"]==winner["slot"]) if winner else p
    final_outputs=outputs[winner["slot"]] if winner else o
    out=Path("stage07-result");out.mkdir(exist_ok=True)
    (out/"evolution.jsonl").write_bytes((PREV/"evolution.jsonl").read_bytes())
    memory=EvolutionMemory(str(out/"evolution.jsonl"))
    for item in results:
        selected=winner is not None and item["slot"]==winner["slot"]
        memory.append(EvolutionRecord(component="compaction:prompt",rationale="Bounded distributed candidate comparison",
             predicted_outcomes=["improved exact retention"],observed_outcomes=[json.dumps(item["decision"],sort_keys=True)],
             verdict="keep" if selected else "rollback",eval_context={"stage":7,"slot":item["slot"],"family_size":SLOTS},
             provenance="NeuralMesh/stage07"))
    assert len(EvolutionMemory(str(out/"evolution.jsonl")))==len(memory)
    (out/"incumbent-prompt.txt").write_text(final_prompt+"\n")
    dump(out/"incumbent-outputs.json",final_outputs)
    def metric(o): return statistics.mean(observed(o[x["name"]],x)["score"] for x in f)
    report={"stage":7,"qualification":"parallel_execution_pass","run":RUN,"commit":COMMIT,"previous_run":str(r["run"]),
            "candidate_workers":SLOTS,"distinct_worker_hosts":len(hosts),"executor_calls":sum(x["receipt"]["calls"] for x in results),
            "candidate_count":len(results),"eligible_candidates":len(winners),"accepted_candidate":winner["slot"] if winner else None,
            "keeps":int(winner is not None),"baseline_strict_score":metric(o),"final_strict_score":metric(final_outputs),
            "family_size":SLOTS,"verifier_sha256":VERIFIER_SHA,"results":results,
            "limitations":["Public development fixtures; no independent holdout","Parallel execution is distinct from new improvement; zero keeps is a valid outcome","Prompt-only, no model weight change","No production activation"]}
    dump(out/"report.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2),flush=True)

if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="prepare": prepare()
    elif mode=="evaluate": evaluate(sys.argv[2])
    elif mode=="reconcile": reconcile()
    else: raise SystemExit("unknown mode")
