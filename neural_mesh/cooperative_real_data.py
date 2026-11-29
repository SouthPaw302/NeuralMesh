"""Preregistered real-data vertical learning experiment."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from sklearn.datasets import load_digits
from sklearn.linear_model import LogisticRegression
import hashlib

def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def save(path, obj):
    p=Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n")

from neural_mesh import swarm20 as w

SEED=20461973
SCHEMA="cooperative-real-data-v1"

def dataset():
    d=load_digits()
    return d.data/16.,d.target

def split(y):
    rng=np.random.default_rng(SEED)
    train=[]; test=[[],[],[]]
    for c in range(10):
        ids=rng.permutation(np.flatnonzero(y==c))
        n=int(.7*len(ids))
        train.extend(ids[:n].tolist())
        for j,part in enumerate(np.array_split(ids[n:],3)): test[j].extend(part.tolist())
    return sorted(train),[sorted(t) for t in test]

def fit(x,y):
    model=LogisticRegression(C=1.,solver="lbfgs",max_iter=1000,tol=1e-7)
    model.fit(x,y)
    assert model.classes_.tolist()==list(range(10))
    return {"coef":model.coef_.tolist(),"intercept":model.intercept_.tolist()}

def predict(model,x):
    z=x@np.asarray(model["coef"]).T+np.asarray(model["intercept"])
    z-=z.max(axis=1,keepdims=True)
    p=np.exp(z)
    return p/p.sum(axis=1,keepdims=True)

def columns(node):
    return list(range(w.NODES.index(node),64,20))

def worker(node,out):
    x,y=dataset(); train,_=split(y); cols=columns(node)
    xx=x[np.ix_(train,cols)]; yy=y[train]
    p={"schema":SCHEMA,"node":node,"train":train,"columns":cols,
       "features":xx.tolist(),"labels":yy.tolist(),"model":fit(xx,yy)}
    save(Path(out)/f"node-{node}.json",{"payload":p,"sha256":digest(p)})

def evaluate(folder,out):
    x,y=dataset(); train,tests=split(y); records={}
    assembled=np.zeros((len(train),64))
    for file in Path(folder).rglob("node-*.json"):
        r=json.loads(file.read_text()); p=r["payload"]; n=p["node"]
        assert r["sha256"]==digest(p) and p["schema"]==SCHEMA
        assert n in w.NODES and n not in records and file.name==f"node-{n}.json"
        assert p["train"]==train and p["columns"]==columns(n) and p["labels"]==y[train].tolist()
        xx=np.asarray(p["features"])
        assert np.array_equal(xx,x[np.ix_(train,columns(n))])
        assert np.allclose(p["model"]["coef"],fit(xx,y[train])["coef"],rtol=1e-8,atol=1e-8)
        assembled[:,columns(n)]=xx
        records[n]=p
    assert set(records)==set(w.NODES)
    assert np.array_equal(assembled,x[train])
    assert sorted(c for n in records for c in records[n]["columns"])==list(range(64))
    joint=fit(assembled,y[train])
    prior=np.bincount(y[train],minlength=10)/len(train)
    arms=("mean","product","cooperative")
    losses={a:[] for a in arms}; correct={a:[] for a in arms}
    byclass={a:{str(c):[] for c in range(10)} for a in arms}; cohorts={a:[] for a in arms}
    individual={n:[] for n in records}
    for test in tests:
        yy=y[test]
        local={n:predict(p["model"],x[np.ix_(test,p["columns"])]) for n,p in records.items()}
        for n,p in local.items(): individual[n].extend((p.argmax(axis=1)==yy).tolist())
        stack=np.stack(list(local.values()))
        product=np.log(np.clip(stack,1e-15,1)).sum(axis=0)-19*np.log(prior)
        product-=product.max(axis=1,keepdims=True); product=np.exp(product)
        product/=product.sum(axis=1,keepdims=True)
        preds={"mean":stack.mean(axis=0),"product":product,"cooperative":predict(joint,x[test])}
        for a,p in preds.items():
            loss=-np.log(np.clip(p[np.arange(len(test)),yy],1e-15,1))
            losses[a].extend(loss.tolist()); correct[a].extend((p.argmax(axis=1)==yy).tolist())
            cohorts[a].append(float(loss.mean()))
            for c in range(10): byclass[a][str(c)].extend(loss[yy==c].tolist())
    result={a:{"log_loss":float(np.mean(losses[a])),"accuracy":float(np.mean(correct[a])),
               "cohort_loss":cohorts[a],"class_loss":{c:float(np.mean(v)) for c,v in byclass[a].items()}} for a in arms}
    p=result["cooperative"]; controls=[result[a] for a in arms[:2]]
    gates={"aggregate":all(p["log_loss"]<c["log_loss"] for c in controls),
           "cohorts":sum(all(p["cohort_loss"][i]<c["cohort_loss"][i] for c in controls) for i in range(3))>=2,
           "all_classes":all(p["class_loss"][k]<c["class_loss"][k] for c in controls for k in p["class_loss"]),
           "accuracy":all(p["accuracy"]>=c["accuracy"] for c in controls)}
    report={"schema":SCHEMA,"workers":len(records),"train_count":len(train),"test_counts":list(map(len,tests)),
            **result,"best_individual_accuracy":max(float(np.mean(v)) for v in individual.values()),
            "gates":gates,"accepted":all(gates.values()),"promotion":False}
    save(Path(out)/"metrics.json",report)
    save(Path(out)/"candidate-models.json",{"joint":joint,"local":{n:p["model"] for n,p in records.items()},"promotion":False})
    print(json.dumps(report,indent=2))

def selftest():
    x,y=dataset(); train,tests=split(y)
    allids=train+sum(tests,[])
    assert len(allids)==len(set(allids))==len(y)==1797
    assert sorted(c for n in w.NODES for c in columns(n))==list(range(64))
    p=predict(fit(x[train][:,:3],y[train]),x[train][:5,:3])
    assert np.allclose(p.sum(axis=1),1)
    print("real-data split and solver smoke passed")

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
