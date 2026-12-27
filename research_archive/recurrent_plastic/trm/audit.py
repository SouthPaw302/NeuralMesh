"""Post-run evidence validation and summary; no model calls, no parameter changes."""
import json,math,statistics,hashlib,pathlib
p=pathlib.Path(__file__).resolve().parent
r=json.loads((p/"results.json").read_text())
prov=json.loads((p/"PROVENANCE.json").read_text())
assert hashlib.sha256((p/"run.py").read_bytes()).hexdigest()==prov["run_sha256"]
assert hashlib.sha256((p/"PROTOCOL.md").read_bytes()).hexdigest()==prov["protocol_sha256"]
assert len(r["runs"])==6
assert set((x["seed"],x["arm"]) for x in r["runs"])==set((s,a) for s in [7301,7302,7303] for a in ["recurrent","reset_control"])
for x in r["runs"]:
    assert x["params"]==58754 and x["updates"]==576 and x["forward_calls"]==1728
    assert len(x["train_losses"])==3
    for s in ["iid","ood"]:
        d=x["results"][s];assert d["n"]==512 and len(d["correct"])==3
        assert all(n/512==a for n,a in zip(d["correct"],d["accuracy"]))
def wilson(k,n,z=1.96):
    ph=k/n; center=(ph+z*z/(2*n))/(1+z*z/n);spread=z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/(1+z*z/n)
    return [center-spread,center+spread]
m={}
for arm in ["recurrent","reset_control"]:
    rows=[x for x in r["runs"] if x["arm"]==arm];m[arm]={"train_seconds_total":sum(x["train_seconds"] for x in rows),"train_seconds_mean":statistics.mean(x["train_seconds"] for x in rows)}
    for s in ["iid","ood"]:
        counts=[sum(x["results"][s]["correct"][i] for x in rows) for i in range(3)];n=sum(x["results"][s]["n"] for x in rows)
        m[arm][s]={"correct":counts,"n":n,"accuracy":[k/n for k in counts],"naive_wilson_interval_final":wilson(counts[-1],n),"mean_loss":[statistics.mean(x["results"][s]["loss"][i] for x in rows) for i in range(3)],"seconds":sum(x["results"][s]["seconds"] for x in rows)}
diffs={}
for s in ["iid","ood"]:
    diffs[s]=[(next(x for x in r["runs"] if x["seed"]==seed and x["arm"]=="recurrent")["results"][s]["accuracy"][-1]-next(x for x in r["runs"] if x["seed"]==seed and x["arm"]=="reset_control")["results"][s]["accuracy"][-1]) for seed in [7301,7302,7303]]
files={}
for f in p.glob("weights-*.pt"):files[f.name]={"bytes":f.stat().st_size,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()}
assert len(files)==6
out={"schema":"TRM-CPU-QUALIFICATION-AUDIT-v1","evidence_validated":True,"runs":6,"chance":0.125,"aggregate":m,"paired_seed_final_accuracy_diffs":diffs,"weights":files,"scope":"Wilson intervals naively pool independent cases, ignoring training-seed variance; descriptive only. Training budget fixed; conclusions limited to this task and budget."}
(p/"AUDIT.json").write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
