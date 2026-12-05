"""Fixed stage-5 experiment; see docs/COOPERATIVE_STATS_PROTOCOL.md."""
import argparse
import hashlib
import json
import math
import random
import statistics
from pathlib import Path
from neural_mesh import sparse20 as s, swarm20 as w

SEED = 914807
TEST = (891103, 891127, 891151)
D = 11
COUNT = 360
SCHEMA = "cooperative-stats-v1"

def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def features(t):
    dx, dy = (t[3][j]-t[2][j] for j in (0,1))
    px, py = (t[2][j]-t[1][j] for j in (0,1))
    ax, ay = dx-px, dy-py
    return [dx,dy,ax,ay,(t[3][0]-t[0][0])/3,(t[3][1]-t[0][1])/3,
            math.tanh(2*ax),math.tanh(2*ay),math.tanh(px*dy-py*dx),
            min(2.,math.hypot(ax,ay)),1.]

def stats(node, wave):
    g = [[0.]*D for _ in range(D)]
    b = [[0.,0.] for _ in range(D)]
    inputs = []
    for i in range(COUNT):
        mode = s._specialized_regime(SEED,node,i,wave)
        track,label = s.observed(SEED+wave*10007,i,mode,node)
        z = features(track)
        y = [label[a]-track[-1][a] for a in (0,1)]
        inputs.append([mode,track,label])
        for j in range(D):
            for k in range(D):
                g[j][k] += z[j]*z[k]
            for a in (0,1):
                b[j][a] += z[j]*y[a]
    return {"g":g,"b":b,"count":COUNT,"input_sha256":digest(inputs)}

def save(path,obj):
    p=Path(path)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n")

def worker(node,out):
    assert node in w.NODES
    p={"schema":SCHEMA,"node":node,"seed":SEED,"base":stats(node,1),"extra":stats(node,2)}
    save(Path(out)/f"node-{node}.json",{"payload":p,"sha256":digest(p)})

def validate(q):
    assert q["count"]==COUNT
    assert len(q["g"])==len(q["b"])==D
    assert len(q["input_sha256"])==64
    assert all(len(row)==D for row in q["g"])
    assert all(len(row)==2 for row in q["b"])
    assert all(math.isfinite(x) for row in q["g"]+q["b"] for x in row)
    assert all(q["g"][i][i]>=0 for i in range(D))
    assert all(abs(q["g"][i][j]-q["g"][j][i])<1e-8 for i in range(D) for j in range(D))

def load(folder):
    result={}
    for path in Path(folder).rglob("node-*.json"):
        r=json.loads(path.read_text())
        p=r["payload"]; n=p["node"]
        assert r["sha256"]==digest(p) and p["schema"]==SCHEMA and p["seed"]==SEED
        assert n in w.NODES and n not in result and path.name==f"node-{n}.json"
        for arm in ("base","extra"): validate(p[arm])
        assert p["base"]["input_sha256"]!=p["extra"]["input_sha256"]
        result[n]=p
    assert set(result)==set(w.NODES)
    assert len({r[arm]["input_sha256"] for r in result.values() for arm in ("base","extra")})==40
    return result

def fit(terms):
    # Fixed ridge regression using Gaussian elimination with partial pivoting.
    a=[[sum(weight*q["g"][i][j] for q,weight in terms)+(1. if i==j else 0.)
        for j in range(D)]+[sum(weight*q["b"][i][k] for q,weight in terms) for k in (0,1)]
       for i in range(D)]
    for i in range(D):
        p=max(range(i,D),key=lambda j:abs(a[j][i]))
        a[i],a[p]=a[p],a[i]
        scale=a[i][i]
        assert abs(scale)>1e-12
        a[i]=[v/scale for v in a[i]]
        for j in range(D):
            if i!=j:
                scale=a[j][i]
                a[j]=[x-scale*y for x,y in zip(a[j],a[i])]
    return [row[D:] for row in a]

def predict(t,coef):
    z=features(t)
    return [t[-1][j]+sum(x*c[j] for x,c in zip(z,coef)) for j in (0,1)]

def score(models):
    seeds={}; regimes={r:[] for r in s.REGIMES}; individuals={n:[] for n in w.NODES}
    for seed in TEST:
        losses=[]
        for i in range(200):
            mode=s.REGIMES[i%len(s.REGIMES)]
            ps={}
            for n in w.NODES:
                t,y=s.observed(seed,i,mode,n)
                ps[n]=predict(t,models[n])
                individuals[n].append(sum((a-b)**2 for a,b in zip(ps[n],y)))
            avg=[statistics.fmean(p[j] for p in ps.values()) for j in (0,1)]
            loss=sum((a-b)**2 for a,b in zip(avg,y))
            losses.append(loss); regimes[mode].append(loss)
        seeds[str(seed)]=statistics.fmean(losses)
    return {"mse":statistics.fmean(seeds.values()),"per_seed":seeds,
            "per_regime":{r:statistics.fmean(v) for r,v in regimes.items()},
            "best_individual_mse":min(statistics.fmean(v) for v in individuals.values())}

def evaluate(folder,out):
    records=load(folder)
    base={}; control={}; peer={}
    for n in w.NODES:
        q=records[n]["base"]
        base[n]=fit([(q,1.)])
        control[n]=fit([(q,1.),(records[n]["extra"],1.)])
        peer[n]=fit([(q,1.)]+[(records[m]["base"],1./19) for m in w.NODES if m!=n])
    b,c,p=map(score,(base,control,peer))
    gates={"beat_base":p["mse"]<b["mse"],"beat_matched":p["mse"]<c["mse"],
           "two_of_three":sum(p["per_seed"][k]<c["per_seed"][k] for k in c["per_seed"])>=2,
           "no_regime_regression":all(p["per_regime"][k]<=c["per_regime"][k] for k in c["per_regime"])}
    report={"schema":SCHEMA,"train_seed":SEED,"heldout":TEST,"workers":len(records),
            "base":b,"matched":c,"cooperative":p,"gates":gates,"accepted":all(gates.values()),
            "promotion":False}
    save(Path(out)/"metrics.json",report)
    save(Path(out)/"candidate-models.json",{"models":peer,"sha256":digest(peer),"promotion":False})
    print(json.dumps(report,indent=2))

def selftest():
    # Solver/packet smoke only; no held-out evaluation.
    q=stats(w.NODES[0],1); validate(q)
    assert q==stats(w.NODES[0],1)
    assert q!=stats(w.NODES[0],2)
    eye={"g":[[float(i==j) for j in range(D)] for i in range(D)],"b":[[2.,4.] for _ in range(D)]}
    assert fit([(eye,1.)])==[[1.,2.] for _ in range(D)]
    assert all(math.isfinite(v) for row in fit([(q,1.)]) for v in row)
    print("cooperative statistics smoke passed")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["worker","evaluate","selftest"])
    parser.add_argument("--node")
    parser.add_argument("--input",default="receipts")
    parser.add_argument("--out",default="proof")
    args=parser.parse_args()
    if args.command=="worker": worker(args.node,args.out)
    elif args.command=="evaluate": evaluate(args.input,args.out)
    else: selftest()
