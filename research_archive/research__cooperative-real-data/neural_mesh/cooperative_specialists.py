"""Preregistered conditional Gaussian specialist learning; standard library only."""
import argparse
import json
import math
import statistics as st
from pathlib import Path
from neural_mesh import sparse20 as s, swarm20 as w
from neural_mesh.cooperative_stats import digest, save
from neural_mesh.cooperative_multiview import mean_track, avg, error

SEED=973241
HELDOUT=(982103,982129,982151)
N=2400
SCHEMA="cooperative-specialists-v1"

def vector(t):
    return [t[i+1][a]-t[i][a] for i in range(3) for a in (0,1)]

def chol(c):
    n=len(c); l=[[0.]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1):
            z=c[i][j]-sum(l[i][k]*l[j][k] for k in range(j))
            l[i][j]=math.sqrt(z) if i==j else z/l[j][j]
    return l

def forward(l,b):
    x=[]
    for i in range(len(l)): x.append((b[i]-sum(l[i][j]*x[j] for j in range(i)))/l[i][i])
    return x

def solve(l,b):
    y=forward(l,b); x=[0.]*len(l)
    for i in reversed(range(len(l))):
        x[i]=(y[i]-sum(l[j][i]*x[j] for j in range(i+1,len(l))))/l[i][i]
    return x

def learn(rows):
    groups={r:[] for r in s.REGIMES}
    for i,(t,y) in enumerate(rows):
        groups[s.REGIMES[i%len(s.REGIMES)]].append(vector(t)+[y[a]-t[-1][a] for a in (0,1)])
    model={}
    for r,vs in groups.items():
        mu=[st.fmean(v[j] for v in vs) for j in range(8)]
        cov=[[sum((v[i]-mu[i])*(v[j]-mu[j]) for v in vs)/len(vs)+(1e-5 if i==j else 0.) for j in range(8)] for i in range(8)]
        l=chol([row[:6] for row in cov[:6]])
        model[r]={"mean":mu,"chol":l,"beta":[solve(l,cov[j][:6]) for j in (6,7)]}
    return model

def predict(t,model):
    v=vector(t); components=[]
    for r in s.REGIMES:
        p=model[r]; d=[v[i]-p["mean"][i] for i in range(6)]
        z=forward(p["chol"],d)
        logp=-.5*sum(x*x for x in z)-sum(math.log(p["chol"][i][i]) for i in range(6))
        mu=[p["mean"][6+a]+sum(x*y for x,y in zip(p["beta"][a],d)) for a in (0,1)]
        components.append((logp,mu))
    top=max(x[0] for x in components)
    weights=[math.exp(logp-top) for logp,_ in components]
    return [t[-1][a]+sum(q*c[1][a] for q,c in zip(weights,components))/sum(weights) for a in (0,1)]

def worker(node,out):
    assert node in w.NODES
    rows=[s.observed(SEED,i,s.REGIMES[i%len(s.REGIMES)],node) for i in range(N)]
    p={"schema":SCHEMA,"node":node,"seed":SEED,"rows":rows,"model":learn(rows)}
    save(Path(out)/f"node-{node}.json",{"payload":p,"sha256":digest(p)})

def load(folder):
    records={}
    for file in Path(folder).rglob("node-*.json"):
        obj=json.loads(file.read_text()); p=obj["payload"]; n=p["node"]
        assert obj["sha256"]==digest(p) and p["schema"]==SCHEMA and p["seed"]==SEED
        assert n in w.NODES and n not in records and file.name==f"node-{n}.json"
        assert len(p["rows"])==N
        for i,(t,y) in enumerate(p["rows"]):
            assert len(t)==4 and all(len(x)==2 for x in t) and len(y)==2
            assert all(math.isfinite(v) for x in t+[y] for v in x)
            assert y==s.target_motion(SEED,i,s.REGIMES[i%len(s.REGIMES)])[4]
        assert p["model"]==learn(p["rows"])
        records[n]=p
    assert set(records)==set(w.NODES)
    assert len({digest(p["rows"]) for p in records.values()})==20
    return records

def evaluate(folder,out):
    records=load(folder)
    models={n:records[n]["model"] for n in w.NODES}
    joint_rows=[(mean_track([records[n]["rows"][i][0] for n in w.NODES]),records[w.NODES[0]]["rows"][i][1]) for i in range(N)]
    joint=learn(joint_rows)
    arms=("independent","inference_only","cooperative")
    scores={a:{"seed":{},"regime":{r:[] for r in s.REGIMES}} for a in arms}
    individual={n:[] for n in w.NODES}
    for seed in HELDOUT:
        losses={a:[] for a in arms}
        for i in range(400):
            r=s.REGIMES[i%len(s.REGIMES)]
            views={n:s.observed(seed,i,r,n) for n in w.NODES}
            y=views[w.NODES[0]][1]; t=mean_track([views[n][0] for n in w.NODES])
            local={n:predict(views[n][0],models[n]) for n in w.NODES}
            for n,p in local.items(): individual[n].append(error(p,y))
            preds={"independent":avg(list(local.values())),
                   "inference_only":avg([predict(t,models[n]) for n in w.NODES]),
                   "cooperative":predict(t,joint)}
            for a,p in preds.items():
                e=error(p,y); losses[a].append(e); scores[a]["regime"][r].append(e)
        for a in arms: scores[a]["seed"][str(seed)]=st.fmean(losses[a])
    result={a:{"mse":st.fmean(scores[a]["seed"].values()),"per_seed":scores[a]["seed"],
               "per_regime":{r:st.fmean(v) for r,v in scores[a]["regime"].items()}} for a in arms}
    p=result["cooperative"]; controls=[result[a] for a in arms[:2]]
    gates={"beat_both":all(p["mse"]<c["mse"] for c in controls),
           "two_of_three":sum(all(p["per_seed"][k]<c["per_seed"][k] for c in controls) for k in p["per_seed"])>=2,
           "no_regime_regression":all(p["per_regime"][r]<=c["per_regime"][r] for r in s.REGIMES for c in controls)}
    report={"schema":SCHEMA,"workers":len(records),"train_seed":SEED,"test_seeds":HELDOUT,
            **result,"best_individual_mse":min(st.fmean(v) for v in individual.values()),
            "gates":gates,"accepted":all(gates.values()),"promotion":False}
    save(Path(out)/"metrics.json",report)
    save(Path(out)/"candidate-models.json",{"joint":joint,"local":models,"sha256":digest({"joint":joint,"local":models}),"promotion":False})
    print(json.dumps(report,indent=2))

def selftest():
    l=chol([[4.,2.],[2.,3.]])
    x=solve(l,[6.,5.]); assert all(abs(y-1.)<1e-9 for y in x)
    rows=[s.observed(SEED,i,s.REGIMES[i%len(s.REGIMES)],w.NODES[0]) for i in range(100)]
    model=learn(rows); assert set(model)==set(s.REGIMES)
    assert all(math.isfinite(x) for x in predict(rows[0][0],model))
    print("specialist mixture smoke passed")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["worker","evaluate","selftest"])
    p.add_argument("--node")
    p.add_argument("--input",default="receipts")
    p.add_argument("--out",default="proof")
    a=p.parse_args()
    if a.command=="worker": worker(a.node,a.out)
    elif a.command=="evaluate": evaluate(a.input,a.out)
    else: selftest()
