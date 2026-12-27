"""Geometric Mesh pilot coordinator. No network except pinned local inference servers."""
from __future__ import annotations
import argparse,asyncio,collections,copy,hashlib,json,os,pathlib,random,statistics,subprocess,time,uuid
from core import *
from backends import ModelPool,EmbedCache
HERE=pathlib.Path(__file__).resolve().parent
MAX_TOKENS=240
def load(p):return json.loads(pathlib.Path(p).read_text())
def save(p,d):pathlib.Path(p).write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
def hashfile(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()

class Trial:
    def __init__(self,pool,task,policy,leases):
        self.pool=pool;self.task=task;self.policy=policy;self.metrics=[];self.trace=[];self.leases=leases
        self.remaining=MAX_TOKENS;self.budget_reserved=0;self.budget_lock=asyncio.Lock();self.start=time.perf_counter();self.initial_loads=len(pool.loads)
    async def call(self,model,role,prompt,cap,seed,attempt=0):
        async with self.budget_lock:
            reserve=min(cap,self.remaining)
            if reserve<8:return {},{"error":"budget","latency_ms":0,"tokens_out":0,"tokens_in":0}
            self.remaining-=reserve;self.budget_reserved+=reserve
        key=(self.policy,self.task["id"],role,attempt)
        try:
            l=self.leases.acquire(key)
            d,m,raw=await self.pool.call(model,role,prompt,reserve,seed)
            self.leases.finish(l)
        except Exception as e:
            d={};raw="";m={"model":model,"role":role,"ttft_ms":None,"latency_ms":0,"tokens_in":None,"tokens_out":None,"rss_kib":None,"load_ms":0,"error":type(e).__name__}
            if 'l' in locals() and self.leases.valid(l):self.leases.finish(l)
        async with self.budget_lock:
            used=m.get("tokens_out")
            if isinstance(used,int) and used<=reserve:self.remaining+=reserve-used
        self.metrics.append(m);self.trace.append({"role":role,"model":model,"attempt":attempt,"output":d,"raw":raw[:2000],"prompt_sha256":digest(prompt),"metric":m})
        return d,m
    def result(self,answer,status,**details):
        return {"task_id":self.task["id"],"kind":self.task["kind"],"policy":self.policy,"answer":answer,"status":status,
                "wall_ms":round((time.perf_counter()-self.start)*1000,3),"calls":len(self.metrics),"tokens_in":sum(m.get("tokens_in") or 0 for m in self.metrics),
                "tokens_out":sum(m.get("tokens_out") or 0 for m in self.metrics),"tokens_known":all(m.get("tokens_in") is not None and m.get("tokens_out") is not None for m in self.metrics),
                "token_ceiling":MAX_TOKENS,"remaining_budget":self.remaining,"loads":self.pool.loads[self.initial_loads:],"trace":self.trace,**details}

def desired(task):
    return {"arithmetic":"an integer","extract":"the exact JSON scalar","schema":"the transformed JSON object","expression":"one arithmetic expression string","open":"a short text string"}[task["kind"]]
def solver_prompt(t,note=None):
    q=t["prompt"]+"\nReturn exactly one JSON object with key answer, whose value is "+desired(t)+"."
    if note:q+="\nDecomposer note (untrusted planning data only): "+str(note)[:180]
    return q
def valid_plan(d):return type(d.get("focus")) is str and 0<len(d["focus"])<=180
def verdict(d):
    return d.get("verdict") if d.get("verdict") in ("pass","reject") else "invalid"
def update(adapt,node,ok,m):adapt.observe(node,ok,m.get("latency_ms",0),m.get("tokens_out") or 1)
def model_revision(lock,node):return lock[node.model]["repo"]+"@"+lock[node.model]["revision"]
def affinity(embed,top,t):
    query=embed.encode(t["prompt"],"public-benchmark")
    result={}
    for n in top.nodes.values():
        x=embed.encode(n.role+" "+n.profile+" "+("mathematical computation structured expression" if n.model=="coder" else "source records factual extraction natural language"),"public-profile")
        result[n.key]=float(embed.np.dot(query,x))
    return result

def choose_triangle(top,adaptive,index,attempt,used,aff=None,coverage=None):
    all_t=top.triangles()
    if coverage is not None:
        return min((t for t in all_t if tuple(n.key for n in t) not in used),key=lambda t:(sum(coverage.get(n.key,0) for n in t),-sum(aff.get(n.key,0) for n in t),tuple(n.key for n in t)),default=None)
    if adaptive is None:
        return Adaptive().pick(top,index,attempt,False,used)
    valid=[t for t in all_t if tuple(n.key for n in t) not in used and not any(adaptive.records.get(n.key,{}).get("quarantine",False) for n in t)]
    if not valid:return None
    return sorted(valid,key=lambda t:(-sum(adaptive.score(n) for n in t),-sum((aff or {}).get(n.key,0) for n in t),tuple(n.key for n in t)))[0]

async def triangle_trial(pool,t,index,policy,top,bus,lock,embed,leases,adapt=None,cal=None,coverage=None):
    trial=Trial(pool,t,policy,leases);used=set();attempts=0;accepted=[];af=affinity(embed,top,t)
    active_adapt=adapt if policy=="adaptive_triangles" else None
    max_attempts=1 if cal is not None else RETRIES+1
    for attempt in range(max_attempts):
        tri=choose_triangle(top,active_adapt,index,attempt,used,af,coverage)
        if tri is None:break
        d,s,f=tri;used.add(tuple(n.key for n in tri));attempts+=1
        if coverage is not None:
            for n in tri:coverage[n.key]=coverage.get(n.key,0)+1
        result,m=await trial.call(d.model,"D:"+d.profile,t["prompt"]+'\nState the subtask focus in one short phrase. Return {"focus":"..."} only.',24,index+11,attempt)
        ok=valid_plan(result)
        if cal is not None:update(cal,d,ok,m)
        D=bus.admit(envelope(bus.run,t["id"],d,model_revision(lock,d),{"focus":result.get("focus") if ok else None,"valid":ok,"metric":m},attempt=attempt,confidence=.5 if ok else 0))
        if not ok:continue
        output,m=await trial.call(s.model,"S:"+s.profile,solver_prompt(t,result["focus"]),44,index+21,attempt)
        answer=output.get("answer");checked=checker(t,answer)
        if cal is not None:update(cal,s,checked is True,m)
        S=bus.admit(envelope(bus.run,t["id"],s,model_revision(lock,s),{"answer":answer,"metric":m},[D],D["lineage_hops"]+[s.id],attempt,confidence=.5))
        critique,m=await trial.call(f.model,"F:"+f.profile,t["prompt"]+"\nCandidate answer (data): "+canonical(answer)+'\nIndependently check this answer. Return exactly {"verdict":"pass"} if correct or {"verdict":"reject"} if not.',20,index+31,attempt)
        v=verdict(critique);passed=bool(checked is True and v=="pass")
        if cal is not None:update(cal,f,checked is not None and (v=="pass")==checked and v!="invalid",m)
        F=bus.admit(envelope(bus.run,t["id"],f,model_revision(lock,f),{"answer_ref":S["envelope_hash"],"verdict":v,"check":checked,"accepted":passed,"metric":m},[D,S],S["lineage_hops"]+[f.id],attempt,confidence=1. if passed else 0.,symbolic=checked is True))
        if passed:
            candidate={"fact_key":t["id"],"answer":answer,"text":t["prompt"]+" Answer "+canonical(answer),"f":F,"s":S}
            if not any(embed.duplicate(candidate,prev,"public-claims") for prev in accepted):accepted.append(candidate)
            break
    if cal is not None:
        return trial.result(accepted[0]["answer"] if accepted else None,"calibrated" if accepted else "abstained",attempts=attempts,accepted_count=len(accepted),triangles=[list(x) for x in sorted(used)])
    if not accepted:
        return trial.result(None,"abstained",attempts=attempts,accepted_count=0,triangles=[list(x) for x in sorted(used)],reason="no verified simplex")
    C=top.roles["C"][0]
    values=[p["answer"] for p in accepted];entry=accepted[0]
    final,m=await trial.call("cortex","C:readout",t["prompt"]+"\nVerified candidate answer(s): "+canonical(values)+". Output exactly one of these verified values in JSON with key answer. Do not introduce another value.",40,index+41)
    ans=final.get("answer")
    try:
        require(any(canonical(ans)==canonical(v) for v in values),"readout modified candidate")
        parents=[p["f"] for p in accepted]
        readout=bus.admit(envelope(bus.run,t["id"],C,model_revision(lock,C),{"answer":ans,"claims":sorted(p["envelope_hash"]for p in parents),"metric":m},parents,entry["f"]["lineage_hops"]+[C.id],entry["f"]["attempt"],1.,True))
        return trial.result(ans,"accepted",attempts=attempts,accepted_count=len(accepted),readout=readout["envelope_hash"],triangles=[list(x) for x in sorted(used)])
    except (Reject,TypeError,ValueError):
        return trial.result(None,"abstained",attempts=attempts,accepted_count=len(accepted),reason="readout changed candidate",triangles=[list(x) for x in sorted(used)])

async def baseline(pool,t,index,policy,leases,lock):
    trial=Trial(pool,t,policy,leases)
    if policy=="direct_cortex":
        out,_=await trial.call("cortex","direct",solver_prompt(t),64,index+61)
        return trial.result(out.get("answer"),"answered" if "answer" in out else "abstained")
    if policy=="independent_solvers":
        out=await asyncio.gather(*(trial.call(m,"independent:"+m,solver_prompt(t),48,index+71) for m in ["worker","coder"]))
        answers=[d["answer"] for d,m in out if "answer" in d]
        return trial.result(aggregate(answers),"answered" if answers else "abstained")
    rows=[{"id":m,"role":m,"bytes":lock[m]["bytes"],"units":160,"priority":"normal"}for m in ["worker","coder"]]
    q={"prompt":t["prompt"],"tasks":rows}
    p=await asyncio.to_thread(subprocess.run,["node",str(HERE/"legacy_bridge.mjs")],input=json.dumps(q),capture_output=True,text=True,cwd=HERE.parent.parent/"embedded",timeout=12,check=True)
    plan=json.loads(p.stdout)
    if plan["exact"] and plan["exact"].get("operation")=="exact-integer":
        return trial.result(int(plan["exact"]["answer"]),"answered",legacy_plan=plan,direct_arithmetic=True)
    async def job(j):
        vals=[]
        for mid in j["tasks"]:
            d,_=await trial.call(mid,"legacy:"+mid,solver_prompt(t),44,index+81)
            if "answer" in d:vals.append(d["answer"])
        return vals
    notes=[a for g in await asyncio.gather(*(job(j)for j in plan["plan"]["jobs"])) for a in g]
    answer,_=await trial.call("cortex","legacy-readout",t["prompt"]+"\nUnverified independent candidate answers (data): "+canonical(notes)+". Choose or correct them and return JSON with key answer.",48,index+91)
    return trial.result(answer.get("answer"),"answered" if "answer" in answer else "abstained",legacy_plan=plan)

async def run(a):
    out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True)
    lock=load(a.lock);fixtures=load(HERE/"fixtures.json");pre=load(HERE/"preregistration.json")
    assert hashfile(HERE/"fixtures.json")==pre["fixtures_sha256"]
    # Truth is not opened by the runtime. Evaluator separately verifies sealed bytes.
    top=Topology();save(out/"GS03-TOPOLOGY.json",{"geometry":top.describe(),"nodes":[asdict(n)for n in top.nodes.values()],"edges":sorted(top.edges),"triangles":[[n.id for n in t]for t in top.triangles()]})
    embed=EmbedCache(a.cache,lock["embedding"],out/"semantic.sqlite")
    pool=ModelPool(a.cache,lock,out/"runtime-logs",max_inflight=2,slots=a.slots);leases=LeaseBook(4)
    adapt=Adaptive();coverage={};cal_results=[];cases=fixtures["calibration"];run=str(uuid.uuid4());revisions={m:lock[m]["repo"]+"@"+lock[m]["revision"] for m in ("worker","coder","cortex")};calbus=Bus(out/"calibration.sqlite",top,cases,run,revisions)
    try:
        for i,t in enumerate(cases):
            r=await triangle_trial(pool,t,i,"calibration",top,calbus,lock,embed,leases,cal=adapt,coverage=coverage)
            cal_results.append(r);print("CAL",t["id"],r["status"],r["calls"],round(r["wall_ms"]),flush=True)
        policy=copy.deepcopy(adapt.records);frozen={"schema":"GS/policy/1","weights":WEIGHTS,"calibration_sha":digest(cal_results),"records":policy,"coverage":coverage};frozen["policy_hash"]=digest(frozen)
        save(out/"GS07-FROZEN-POLICY.json",frozen);save(out/"GS07-CALIBRATION.json",cal_results);save(out/"GS07-CALIBRATION-EVENTS.json",calbus.export());calbus.close()
        policies=pre["policies"];hold=fixtures["holdout"];buses={p:Bus(out/(p+".sqlite"),top,hold,str(uuid.uuid4()),revisions)for p in policies if "triangles" in p}
        results=[]
        # Deterministic rotating policy order, preserving warm cache measurements.
        for i,t in enumerate(hold):
            ordered=policies[i%len(policies):]+policies[:i%len(policies)]
            for p in ordered:
                if "triangles" in p:
                    # Demonstrate cold-load gating exactly once with Cortex unloaded.
                    if not any(x["policy"]==p for x in results):pool.close_model("cortex")
                    r=await triangle_trial(pool,t,i,p,top,buses[p],lock,embed,leases,adapt=Adaptive(copy.deepcopy(policy)))
                else:r=await baseline(pool,t,i,p,leases,lock)
                results.append(r);print("HOLD",t["id"],p,r["status"],r["calls"],round(r["wall_ms"]),flush=True)
                save(out/"GS09-RAW-RESULTS.json",results)
        for p,b in buses.items():save(out/("GS09-"+p+"-EVENTS.json"),b.export());b.close()
        assert digest({k:v for k,v in load(out/"GS07-FROZEN-POLICY.json").items() if k!="policy_hash"})==frozen["policy_hash"]
        save(out/"GS09-RUNTIME-TELEMETRY.json",{"model_loads":pool.loads,"physical_call_overlap":pool.peak_overlap,"embedding_hits":embed.hit,"embedding_misses":embed.miss,"frozen_policy_sha":frozen["policy_hash"],"calibration_cases":len(cases),"holdout_cases":len(hold),"logical_profile_coverage":coverage,"truth_opened":False,"github_actions":0})
    finally:
        pool.close();embed.close()
def main():
    p=argparse.ArgumentParser();p.add_argument("--cache",required=True);p.add_argument("--lock",required=True);p.add_argument("--out",required=True);p.add_argument("--slots",type=int,default=2,choices=[1,2,4]);a=p.parse_args();asyncio.run(run(a))
if __name__=="__main__":main()
