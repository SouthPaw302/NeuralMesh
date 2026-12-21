"""NEXUS/1: finite typed task routing and auditable, coordinator-mediated messages."""
import argparse, copy, json, re, subprocess, sys, tempfile, time, uuid
from pathlib import Path
N02=Path(__file__).resolve().parents[1]/"n02"
sys.path.insert(0,str(N02))
from runtime import canonical, fingerprint, run_batch, WORKERS, validate

KINDS=set(WORKERS)|{"generate"}
PIN="eb0d67c7e3b7d40f42d681b5f2eff4cef78968afe3f76c954f987dd870327a2a"
IDENT=re.compile(r"[a-zA-Z0-9_-]{1,64}\Z")
LIMIT=16
GENESIS="0"*64

def references(value,depth=0):
    if depth>20: raise ValueError("template nested too deeply")
    if isinstance(value,dict):
        if "$ref" in value:
            if set(value)!={"$ref"}: raise ValueError("reference must be exclusive")
            r=value["$ref"]
            if not isinstance(r,dict) or set(r)!={"task","path"} or not isinstance(r["task"],str) or not IDENT.fullmatch(r["task"]): raise ValueError("invalid reference")
            p=r["path"]
            if not isinstance(p,list) or not 1<=len(p)<=8 or any(not ((type(k)==int and 0<=k<=10000) or (isinstance(k,str) and 1<=len(k)<=128)) for k in p):raise ValueError("invalid reference path")
            yield r
        else:
            for v in value.values():yield from references(v,depth+1)
    elif isinstance(value,list):
        for v in value:yield from references(v,depth+1)

def check_plan(plan, workers):
    if type(workers)!=int or not 1<=workers<=4:raise ValueError("workers must be 1..4")
    if not isinstance(plan,list) or not 1<=len(plan)<=LIMIT:raise ValueError("plan must have 1..16 tasks")
    if len(canonical(plan))>2_000_000:raise ValueError("plan too large")
    tasks={};deps={}
    for t in plan:
        if not isinstance(t,dict) or set(t)!={"id","kind","payload"}:raise ValueError("invalid task shape")
        i=t["id"]; k=t["kind"]
        if not isinstance(i,str) or not IDENT.fullmatch(i) or i in tasks:raise ValueError("invalid or duplicate id")
        if not isinstance(k,str) or k not in KINDS or not isinstance(t["payload"],dict):raise ValueError("unknown kind or invalid payload")
        tasks[i]=t;deps[i]={r["task"] for r in references(t["payload"])}
    if sum(t["kind"]=="generate" for t in plan)>1:raise ValueError("one neural task maximum per plan")
    if any(not ds<=tasks.keys() for ds in deps.values()):raise ValueError("unknown dependency")
    seen=set();waves=[]
    while len(seen)<len(tasks):
        wave=[i for i in tasks if i not in seen and deps[i]<=seen]
        if not wave:raise ValueError("cyclic dependency")
        seen.update(wave);waves.append(wave)
    return tasks,deps,waves

def resolve(value,results):
    # Limit expansion before copying referenced results.
    remaining=1_500_000
    def charge(n):
        nonlocal remaining
        remaining-=n
        if remaining<0:raise ValueError("reference expansion exceeds limit")
    def walk(v):
        if isinstance(v,dict):
            if "$ref" in v:
                r=v["$ref"]; out=results[r["task"]]
                for k in r["path"]:
                    if type(k)==int:
                        if not isinstance(out,list) or k>=len(out):raise ValueError("missing list reference")
                    elif not isinstance(out,dict) or k not in out:raise ValueError("missing object reference")
                    out=out[k]
                charge(len(canonical(out)));return copy.deepcopy(out)
            charge(2+len(v))
            for k in v:charge(len(canonical(k))+1)
            return {k:walk(x) for k,x in v.items()}
        if isinstance(v,list):
            charge(2+len(v));return [walk(x) for x in v]
        charge(len(canonical(v)));return v
    return walk(value)

class Ledger:
    def __init__(self):self.run=uuid.uuid4().hex;self.events=[]
    def add(self,kind,src,dst,correlation,body):
        seq=len(self.events)+1
        e={"protocol":"NEXUS/1","sequence":seq,"run_id":self.run,"message_id":f"{self.run}:{seq}","type":kind,"sender":src,"recipient":dst,"correlation_id":correlation,"body":copy.deepcopy(body),"previous_sha256":self.events[-1]["sha256"] if self.events else GENESIS}
        e["sha256"]=fingerprint(e);self.events.append(e);return e

def model_execute(task,bundle):
    base={"id":task["id"],"kind":"generate","input_sha256":fingerprint(task)}
    if bundle is None:return {**base,"status":"blocked","error":"no explicit trusted N01 bundle"}
    try:
        with tempfile.TemporaryDirectory(prefix="nexus-n03-") as d:
            p=Path(d)/"task.json";p.write_bytes(canonical(task))
            proc=subprocess.run(["node",str(N02/"model_worker.mjs"),str(Path(bundle).resolve()),str(p)],capture_output=True,text=True,timeout=90,check=False)
        raw=json.loads(proc.stdout)
        if raw.get("id")!=task["id"] or raw.get("kind")!="generate":raise ValueError("neural receipt identity mismatch")
        if proc.returncode!=0 or raw.get("status")!="done":return {**base,"status":"blocked","error":"model worker did not complete","worker_error":str(raw.get("error",""))[:500]}
        value=raw["result"]
        if raw.get("verified_weight_sha256")!=PIN or not isinstance(value,dict) or set(value)!={"text"} or not isinstance(value["text"],str) or not value["text"].strip() or len(value["text"])>8000:raise ValueError("invalid neural receipt")
        return {**base,"status":"done","result":value,"result_sha256":fingerprint(value),"verified_weight_sha256":PIN,"worker_evidence":raw}
    except (ValueError,KeyError,TypeError,OSError,subprocess.TimeoutExpired) as exc:
        return {**base,"status":"blocked","error":type(exc).__name__+": "+str(exc)[:300]}

def check_receipt(t,r):
    if not isinstance(r,dict) or r.get("id")!=t["id"] or r.get("kind")!=t["kind"] or r.get("input_sha256")!=fingerprint(t):raise ValueError("receipt binding mismatch")
    if r.get("status")=="done":
        if "result" not in r or r.get("result_sha256")!=fingerprint(r["result"]):raise ValueError("receipt result hash mismatch")
        if t["kind"]=="generate":
            if r.get("verified_weight_sha256")!=PIN or not isinstance(r["result"],dict) or set(r["result"])!={"text"} or not isinstance(r["result"]["text"],str) or not r["result"]["text"].strip():raise ValueError("invalid model evidence")
    elif r.get("status") not in {"blocked","rejected"}:raise ValueError("invalid receipt status")

def verify(plan,events,workers):
    tasks,deps,_=check_plan(plan,workers)
    if not isinstance(events,list) or len(events)<3 or len(events)>2*len(plan)+2:raise ValueError("invalid ledger length")
    run=events[0].get("run_id");prev=GENESIS;requests={};terminal={};results={}
    if not isinstance(run,str) or not re.fullmatch(r"[0-9a-f]{32}",run):raise ValueError("invalid run id")
    fields={"protocol","sequence","run_id","message_id","type","sender","recipient","correlation_id","body","previous_sha256","sha256"}
    for n,event in enumerate(events,1):
        if set(event)!=fields:raise ValueError("message fields")
        e={k:v for k,v in event.items() if k!="sha256"}
        if e["protocol"]!="NEXUS/1" or e["run_id"]!=run or e["sequence"]!=n or e["message_id"]!=f"{run}:{n}" or e["previous_sha256"]!=prev or event["sha256"]!=fingerprint(e):raise ValueError("ledger chain or sequence mismatch")
        prev=event["sha256"]; typ=e["type"]; i=e["correlation_id"]; b=e["body"]
        if n==1:
            if typ!="batch.start" or i!=run or e["sender"]!="operator" or e["recipient"]!="coordinator" or b!={"plan_sha256":fingerprint(plan),"workers":workers}:raise ValueError("invalid start")
            continue
        if n==len(events):
            counts={s:list(terminal.values()).count(s) for s in ("done","rejected","blocked","skipped")}
            if typ!="batch.finish" or i!=run or e["sender"]!="coordinator" or e["recipient"]!="operator" or set(terminal)!=set(tasks) or b!={"counts":counts}:raise ValueError("invalid finish")
            continue
        if i not in tasks or i in terminal:raise ValueError("unknown/duplicate terminal task")
        t=tasks[i]; role="worker."+t["kind"]
        if typ=="task.request":
            if i in requests or e["sender"]!="coordinator" or e["recipient"]!=role or not deps[i]<=results.keys():raise ValueError("invalid request")
            expected={**t,"payload":resolve(t["payload"],results)}
            if b!={"task":expected,"input_sha256":fingerprint(expected),"dependencies":sorted(deps[i])}:raise ValueError("request input or reference mismatch")
            requests[i]=expected
        elif typ=="task.result":
            if i not in requests or e["sender"]!=role or e["recipient"]!="coordinator":raise ValueError("unexpected receipt")
            check_receipt(requests[i],b);terminal[i]=b["status"]
            if b["status"]=="done":results[i]=b["result"]
        elif typ=="task.skipped":
            if i in requests or e["sender"]!="coordinator" or e["recipient"]!="operator" or not deps[i]<=terminal.keys():raise ValueError("invalid skip")
            failed=sorted(d for d in deps[i] if d not in results)
            if failed:
                if b!={"reason":"dependency_failed","dependencies":failed}:raise ValueError("invalid skip cause")
            else:
                try:resolve(t["payload"],results)
                except ValueError:
                    if b!={"reason":"reference_unresolved","dependencies":sorted(deps[i])}:raise ValueError("invalid reference skip")
                else:raise ValueError("unjustified skip")
            terminal[i]="skipped"
        else:raise ValueError("unknown message type")
    return {"verified":True,"messages":len(events),"terminal":terminal,"results":results,"head_sha256":prev}

def execute(plan,workers=1,bundle=None):
    tasks,deps,waves=check_plan(plan,workers);ledger=Ledger();results={};terminal={};start=time.monotonic()
    ledger.add("batch.start","operator","coordinator",ledger.run,{"plan_sha256":fingerprint(plan),"workers":workers})
    for wave in waves:
        deterministic=[];neural=[]
        for i in wave:
            t=tasks[i]; failed=sorted(d for d in deps[i] if d not in results)
            if failed:
                ledger.add("task.skipped","coordinator","operator",i,{"reason":"dependency_failed","dependencies":failed});terminal[i]="skipped";continue
            try:resolved={**t,"payload":resolve(t["payload"],results)}
            except ValueError:
                ledger.add("task.skipped","coordinator","operator",i,{"reason":"reference_unresolved","dependencies":sorted(deps[i])});terminal[i]="skipped";continue
            ledger.add("task.request","coordinator","worker."+t["kind"],i,{"task":resolved,"input_sha256":fingerprint(resolved),"dependencies":sorted(deps[i])})
            (neural if t["kind"]=="generate" else deterministic).append(resolved)
        receipts=[]
        if deterministic:
            # Pre-check per-task limit before invoking batch runtime. Invalid rows become explicit rejects.
            accepted=[]
            for t in deterministic:
                try:validate([t],1);accepted.append(t)
                except ValueError as e:receipts.append((t,{"id":t["id"],"kind":t["kind"],"input_sha256":fingerprint(t),"status":"rejected","error":str(e)}))
            # Bounded plan, but reference expansion can increase batch size. Run small groups.
            chunk=[];size=0
            for t in accepted:
                n=len(canonical(t))
                if chunk and size+n>6_000_000:
                    receipts.extend(zip(chunk,run_batch(chunk,min(workers,len(chunk)))["receipts"]));chunk=[];size=0
                chunk.append(t);size+=n
            if chunk:receipts.extend(zip(chunk,run_batch(chunk,min(workers,len(chunk)))["receipts"]))
        for t in neural:receipts.append((t,model_execute(t,bundle)))
        for t,r in receipts:
            check_receipt(t,r);i=t["id"];terminal[i]=r["status"]
            if r["status"]=="done":results[i]=r["result"]
            ledger.add("task.result","worker."+t["kind"],"coordinator",i,r)
    counts={s:list(terminal.values()).count(s) for s in ("done","rejected","blocked","skipped")}
    ledger.add("batch.finish","coordinator","operator",ledger.run,{"counts":counts})
    proof=verify(plan,ledger.events,workers)
    return {"elapsed_ms":(time.monotonic()-start)*1000,"waves":waves,"counts":counts,"ledger":ledger.events,"verification":proof}

def main():
    p=argparse.ArgumentParser();p.add_argument("plan",type=Path);p.add_argument("--workers",type=int,default=1);p.add_argument("--bundle",type=Path);a=p.parse_args()
    if a.plan.stat().st_size>2_000_000:raise SystemExit("plan exceeds limit")
    print(json.dumps(execute(json.loads(a.plan.read_text()),a.workers,a.bundle),indent=2))
if __name__=="__main__":main()
