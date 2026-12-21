"""NEXUS N02: finite, local typed task batches. Python standard library only."""
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import argparse, hashlib, json, os, re, time
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"n04_n10"))
from nexus_tools import WORKERS as COMPUTATIONAL_WORKERS
LIMIT=100_000
MAX_TASKS=64
MAX_WORKERS=4
TOKEN=re.compile(r"[A-Za-z0-9]+")
ID=re.compile(r"\b[A-Z][0-9]{1,12}\b")

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()

def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def text_value(x):
    if not isinstance(x,str) or len(x)>LIMIT: raise ValueError("expected bounded string")
    return x

def tokens(x):
    return TOKEN.findall(text_value(x).lower())

def fieldset(p,keys):
    if not isinstance(p,dict) or set(p)!=set(keys): raise ValueError("invalid payload fields")

def arithmetic(p):
    fieldset(p,["values"])
    v=p["values"]
    if not isinstance(v,list) or not 1<=len(v)<=10_000 or any(type(x)!=int or abs(x)>10**12 for x in v): raise ValueError("expected bounded integer list")
    return {"sum":sum(v),"min":min(v),"max":max(v),"count":len(v)}

def text_stats(p):
    fieldset(p,["text"]); t=text_value(p["text"]); w=tokens(t)
    return {"characters":len(t),"words":len(w),"unique_words":len(set(w))}

def extract_ids(p):
    fieldset(p,["text"])
    return {"ids":list(dict.fromkeys(ID.findall(text_value(p["text"]))))}

def lexical_search(p):
    fieldset(p,["query","documents"]); q=set(tokens(p["query"])); docs=p["documents"]
    if not isinstance(docs,list) or len(docs)>32: raise ValueError("expected bounded document list")
    if not q: raise ValueError("empty query")
    out=[]; seen=set()
    for d in docs:
        fieldset(d,["id","text"]); i=d["id"]
        if not isinstance(i,str) or not 1<=len(i)<=64 or i in seen: raise ValueError("invalid document id")
        seen.add(i)
        score=len(q.intersection(tokens(d["text"])))
        if score: out.append({"id":i,"matched_terms":score})
    return {"hits":sorted(out,key=lambda x:(-x["matched_terms"],x["id"]))[:10]}

def tally(p):
    fieldset(p,["rows","key"]); rows=p["rows"]; key=p["key"]
    if not isinstance(key,str) or not isinstance(rows,list) or len(rows)>10_000: raise ValueError("invalid tally input")
    counts={}
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get(key),str) or len(row[key])>128: raise ValueError("invalid category")
        v=row[key]; counts[v]=counts.get(v,0)+1
    return {"counts":counts,"total":len(rows)}

def digest(p):
    fieldset(p,["text"])
    return {"sha256":hashlib.sha256(text_value(p["text"]).encode()).hexdigest()}
WORKERS={"arithmetic":arithmetic,"text_stats":text_stats,"extract_ids":extract_ids,"lexical_search":lexical_search,"tally":tally,"digest":digest,**COMPUTATIONAL_WORKERS}

def validate(tasks,workers):
    if type(workers)!=int or not 1<=workers<=MAX_WORKERS: raise ValueError("workers must be 1..4")
    if not isinstance(tasks,list) or not 1<=len(tasks)<=MAX_TASKS: raise ValueError("batch must contain 1..64 tasks")
    ids=set()
    for task in tasks:
        fieldset(task,["id","kind","payload"])
        i=task["id"]
        if not isinstance(i,str) or not 1<=len(i)<=64 or i in ids: raise ValueError("duplicate or invalid task id")
        ids.add(i)
        if not isinstance(task["kind"],str) or not isinstance(task["payload"],dict): raise ValueError("invalid kind/payload")
        if len(canonical(task))>1_500_000: raise ValueError("task too large")
    if len(canonical(tasks))>8_000_000: raise ValueError("batch too large")

def execute(task):
    start=time.monotonic_ns()
    receipt={"id":task["id"],"kind":task["kind"],"pid":os.getpid(),"input_sha256":fingerprint(task)}
    try:
        fn=WORKERS.get(task["kind"])
        if not fn: raise ValueError("unsupported worker kind")
        result=fn(task["payload"]); receipt.update(status="done",result=result,result_sha256=fingerprint(result))
    except (ValueError,TypeError) as err:
        receipt.update(status="rejected",error=str(err))
    receipt.update(start_ns=start,end_ns=time.monotonic_ns())
    return receipt

def run_batch(tasks,workers=3):
    validate(tasks,workers); start=time.monotonic_ns()
    if workers==1: receipts=[execute(t) for t in tasks]
    else:
        with ProcessPoolExecutor(max_workers=workers,mp_context=get_context("spawn")) as pool:
            receipts=list(pool.map(execute,tasks,chunksize=1))
    elapsed=time.monotonic_ns()-start
    if [r["id"] for r in receipts]!=[t["id"] for t in tasks]: raise RuntimeError("receipt mismatch")
    events=sorted([(r["start_ns"],1) for r in receipts]+[(r["end_ns"],-1) for r in receipts])
    active=peak=0
    for _,delta in events:
        active+=delta; peak=max(peak,active)
    return {"requested_workers":workers,"pids":sorted({r["pid"] for r in receipts}),"peak_task_overlap":peak,"elapsed_ms":elapsed/1e6,"receipts":receipts}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("batch",type=Path);ap.add_argument("--workers",type=int,default=3);a=ap.parse_args()
    if a.batch.stat().st_size>8_000_000: raise SystemExit("batch exceeds limit")
    print(json.dumps(run_batch(json.loads(a.batch.read_text()),a.workers),indent=2))
if __name__=="__main__": main()
