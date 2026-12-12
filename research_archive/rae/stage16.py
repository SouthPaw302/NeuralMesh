"""Stage 16: model/runtime and answer-format diagnosis, not autonomous promotion."""
import os,sys,json,time,statistics,re,subprocess,urllib.request
from pathlib import Path
from contextlib import contextmanager
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"research_archive/ldv-rsi")]
from neural_mesh.mesh import digest,save,load
from neural_mesh.rae import Task,Config,PublicBrain
from neural_mesh.rae_learning import run_strategy,paired_decision
from neural_mesh.second_brain import initialize
from neural_mesh.second_brain.maintenance import writer,source,knowledge
from contextlib import closing
from stage08 import generate,runtime,call,sha,VERIFIER_SHA
LOCK=load(Path(__file__).with_name("stage16_models.json"))
RUN=os.environ["GITHUB_RUN_ID"];COMMIT=os.environ["GITHUB_SHA"]
CFG=Config("public-brain","full","direct")
OUT=Path("stage16")
OUT.mkdir(exist_ok=True)
PRIOR=Path("rae-stage12-15-evidence")
def check_prior():
    p=load(PRIOR/"stage15.json")
    assert p["run"]=="48944960253" and p["commit"]=="28ee2168c8ca1fec2ed61f5effd06c161f43a0f7"
    assert p["qualification"]=="composition_search_execution_pass" and p["accepted_composition"]=="C0"
    assert sha(ROOT/"research_archive/ldv-rsi/verifier.py")==VERIFIER_SHA

def cases():
    # Fresh development cases, same arithmetic and evidence task families.
    result=[]
    for i,(a,b,c) in enumerate([(11,8,15),(23,5,19),(7,13,12),(18,6,17),(27,4,9),(14,9,25)]):
        result.append({"id":f"math-{i}","family":"arithmetic","question":f"A shipment has {a} boxes with {b} items in each. {c} items are removed. How many remain? Return only the integer.","query":"quantity","expected":str(a*b-c)})
    for i,(a,b) in enumerate([(82,19),(117,29),(95,16),(73,21),(142,33),(68,14)]):
        term=f"diagstation{i}"
        result.append({"id":f"evidence-{i}","family":"evidence","question":f"Using the verified record for {term}, subtract the adjustment from the count. Return only the integer. If no verified record is available, return UNKNOWN.","query":term,"expected":str(a-b),"count":a,"adjustment":b})
    return result

def brain():
    path=OUT/"synthetic.sqlite3";initialize(path)
    with closing(writer(path)) as db,db:
        db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",("rae","rae","NeuralMesh","public","main",None,0,"https://example.invalid","synthetic","now"))
        for c in cases():
            if c["family"]!="evidence":continue
            term=c["query"]
            for conf,count,adj in [("verified-run",c["count"],c["adjustment"]),("unverified",c["count"]+13,0)]:
                sid=source(db,"rae","Synthetic measurement","https://example.invalid/"+term+"/"+conf,"v1","git","public")
                knowledge(db,"rae",sid,"experiment",term,f"{term}: {conf} count {count}, adjustment {adj}.",conf)
    return PublicBrain(path,"rae")

def exact(text,expected):return isinstance(text,str) and text.strip()==str(expected)
def normalized(text):
    # Restricted parser: accepts an entire single answer, not arbitrary numbers
    # embedded in reasoning, multiple answers or wrong explanations.
    if not isinstance(text,str):return None
    t=text.strip()
    m=re.fullmatch(r"(?:Answer:\s*)?([+-]?\d+)\.?",t,re.I)
    if m:return str(int(m.group(1)))
    m=re.fullmatch(r"\\boxed\{([+-]?\d+)\}",t)
    if m:return str(int(m.group(1)))
    m=re.fullmatch(r"\*\*([+-]?\d+)\*\*",t)
    return str(int(m.group(1))) if m else None

@contextmanager
def native_runtime(folder):
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/"server.log").open("w") as log:
        p=subprocess.Popen([os.environ["LLAMA_SERVER"],"-m",os.environ["MODEL_PATH"],"-ngl","0","-t","4","-c","4096","--host","127.0.0.1","--port","8089","-np","1","--jinja"],stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(180):
                if p.poll() is not None:raise RuntimeError("native CPU server exited")
                try:
                    if call("/health").get("status")=="ok":break
                except OSError:pass
                time.sleep(1)
            else:raise RuntimeError("CPU server not ready")
            yield
        finally:
            p.terminate()
            try:p.wait(timeout=15)
            except subprocess.TimeoutExpired:p.kill();p.wait()

def native(system,user):
    start=time.monotonic()
    response=call("/v1/chat/completions",{"model":"local","messages":[{"role":"system","content":system},{"role":"user","content":user}],
        "max_tokens":128,"temperature":0,"seed":42,"stream":False,"chat_template_kwargs":{"enable_thinking":False}},300)
    choice=response["choices"][0]
    msg=choice["message"];output=msg.get("content") or ""
    return {"output":output,"tokens":response.get("usage",{}).get("completion_tokens",0),"seconds":time.monotonic()-start,
        "finish_reason":choice.get("finish_reason"),"reasoning_tokens_present":bool(msg.get("reasoning_content"))}

def evaluate(arm):
    assert arm in LOCK and os.environ["MODEL_SHA"]==LOCK[arm]["sha256"]
    check_prior()
    b=brain();rows=[]
    use_legacy=arm=="qwen-legacy"
    with (runtime(OUT/"runtime") if use_legacy else native_runtime(OUT/"runtime")):
        for c in cases():
            raw={}
            def infer(s,u):
                x=generate(s,u,42,0) if use_legacy else native(s,u)
                raw.update(x)
                # Preserve empty/truncated responses as failures; do not fabricate answers.
                return x
            task=Task(c["id"],c["question"],c["query"])
            try:
                r=run_strategy(task,CFG,"none",infer,b)
                out=r["output"];boundary="pass"
            except ValueError:
                if not raw:raise
                out=raw.get("output","");boundary="invalid_response"
                r=None
            row={"case":c["id"],"family":c["family"],"output":out,"receipt":r,"boundary":boundary,
                 "exact":exact(out,c["expected"]),"normalized":normalized(out)==c["expected"],
                 "tokens":raw.get("tokens",0),"seconds":raw.get("seconds",0),"finish_reason":raw.get("finish_reason")}
            rows.append(row)
            with (OUT/"calls.jsonl").open("a") as f:f.write(json.dumps(row)+"\n")
            print(arm,c["id"],"exact",row["exact"],"normalized",row["normalized"],flush=True)
    save(OUT/"receipt.json",{"run":RUN,"commit":COMMIT,"arm":arm,"model_sha256":LOCK[arm]["sha256"],"runtime":LOCK[arm]["runtime"],"gpu_layers":0,
         "cases_sha256":digest(cases()),"calls":len(rows),"calls_sha256":sha(OUT/"calls.jsonl")})

def reconcile():
    check_prior()
    previous=load(PRIOR/"composition-trials.json")
    historical=[]
    for r in previous["outputs"]["C0"]:
        x=r["receipt"]["output"];e=str(r["expected"])
        historical.append({"case":r["case"],"exact":exact(x,e),"normalized":normalized(x)==e,"output":x})
    summary={}; outputs={}; unavailable=[]
    for arm in LOCK:
        folder=Path("stage16-workers")/("rae-stage16-"+arm)
        if not (folder/"receipt.json").exists():
            unavailable.append(arm);continue
        rec=load(folder/"receipt.json")
        assert rec["run"]==RUN and rec["commit"]==COMMIT and rec["arm"]==arm and rec["model_sha256"]==LOCK[arm]["sha256"]
        assert rec["runtime"]==LOCK[arm]["runtime"] and rec["gpu_layers"]==0 and rec["cases_sha256"]==digest(cases()) and rec["calls"]==12 and rec["calls_sha256"]==sha(folder/"calls.jsonl")
        rows=[json.loads(l) for l in (folder/"calls.jsonl").read_text().splitlines()]
        assert [r["case"] for r in rows]==[c["id"] for c in cases()]
        for r,c in zip(rows,cases()):
            assert r["exact"]==exact(r["output"],c["expected"]) and r["normalized"]==(normalized(r["output"])==c["expected"])
            assert r["tokens"]>=0 and r["seconds"]>=0
            if r["receipt"]:
                assert r["receipt"]["output"]==r["output"] and r["receipt"]["output_sha256"]==digest(r["output"])
                assert r["receipt"]["config_sha256"]==CFG.fingerprint
        outputs[arm]=rows
        summary[arm]={"exact_accuracy":statistics.mean(r["exact"] for r in rows),"normalized_accuracy":statistics.mean(r["normalized"] for r in rows),
            "arithmetic_exact":statistics.mean(r["exact"] for r in rows if r["family"]=="arithmetic"),
            "evidence_exact":statistics.mean(r["exact"] for r in rows if r["family"]=="evidence"),
            "tokens":sum(r["tokens"] for r in rows),"inference_seconds":sum(r["seconds"] for r in rows)}
    comparisons={}
    if "qwen-legacy" in outputs:
        old={r["case"]:r["exact"] for r in outputs["qwen-legacy"]}
        for arm,rows in outputs.items():
            if arm!="qwen-legacy":comparisons[arm]=paired_decision(list(old),old,{r["case"]:r["exact"] for r in rows},3)
    ranked=sorted(summary,key=lambda a:(-summary[a]["exact_accuracy"],summary[a]["inference_seconds"],a))
    report={"stage":16,"run":RUN,"commit":COMMIT,"qualification":"diagnostic_execution_pass" if len(summary)==len(LOCK) else "diagnostic_partial",
        "historical_exact":statistics.mean(r["exact"] for r in historical),"historical_normalized":statistics.mean(r["normalized"] for r in historical),
        "arms":summary,"unavailable":unavailable,"comparisons":comparisons,"ranking":ranked,
        "recommended_for_further_testing":ranked[0] if ranked else None,"automatic_promotion":False,
        "limitations":["12 synthetic development cases; no external validation","Native vs legacy also changes runtime version; not a pure template ablation","Normalized parser is diagnostic only; strict score governs comparisons","All models use CPU, Q4_K_M, 128 generation tokens; no paid inference"]}
    save(OUT/"report.json",report);save(OUT/"historical-format-diagnostic.json",historical);save(OUT/"outputs.json",outputs)
    print(json.dumps(report,indent=2),flush=True)
    if unavailable:raise SystemExit("Partial diagnostic; missing model results preserved")
if __name__=="__main__":
    if sys.argv[1]=="evaluate":evaluate(sys.argv[2])
    elif sys.argv[1]=="reconcile":reconcile()
    else:raise SystemExit("unknown mode")
