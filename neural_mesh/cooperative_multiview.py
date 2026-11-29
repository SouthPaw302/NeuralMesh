"""Preregistered 20-view shared learning. See COOPERATIVE_MULTIVIEW_PROTOCOL."""
import argparse
import json
import math
import statistics as st
from pathlib import Path
from neural_mesh import sparse20 as s, swarm20 as w
from neural_mesh.cooperative_stats import digest, features, fit, predict, save, D

SEED=938411
HELDOUT=(961013,961037,961079)
N=2400
SCHEMA="cooperative-multiview-v1"

def training(node):
    return [s.observed(SEED,i,s.REGIMES[i%len(s.REGIMES)],node) for i in range(N)]

def learn(rows):
    g=[[0.]*D for _ in range(D)]
    b=[[0.,0.] for _ in range(D)]
    for t,y in rows:
        z=features(t)
        d=[y[a]-t[-1][a] for a in (0,1)]
        for j in range(D):
            for k in range(D): g[j][k]+=z[j]*z[k]
            for a in (0,1): b[j][a]+=z[j]*d[a]
    return fit([({"g":g,"b":b},1.)])

def mean_track(tracks):
    return [[st.fmean(t[i][a] for t in tracks) for a in (0,1)] for i in range(4)]

def worker(node,out):
    assert node in w.NODES
    rows=training(node)
    p={"schema":SCHEMA,"node":node,"seed":SEED,"rows":rows,"weights":learn(rows)}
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
        assert p["weights"]==learn(p["rows"])
        records[n]=p
    assert set(records)==set(w.NODES)
    assert len({digest(p["rows"]) for p in records.values()})==20
    return records

def error(p,y): return sum((a-b)**2 for a,b in zip(p,y))
def avg(preds): return [st.fmean(p[a] for p in preds) for a in (0,1)]

def evaluate(folder,out):
    records=load(folder)
    models={n:records[n]["weights"] for n in w.NODES}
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
            y=views[w.NODES[0]][1]
            t=mean_track([views[n][0] for n in w.NODES])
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
    p=result["cooperative"]
    controls=[result[a] for a in arms[:2]]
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
    t=[[0.,0.],[1.,2.],[2.,4.],[3.,6.]]
    assert mean_track([t,t])==t
    rows=[(t,[4.,8.])]*20
    assert all(math.isfinite(x) for row in learn(rows) for x in row)
    print("multiview smoke passed")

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
