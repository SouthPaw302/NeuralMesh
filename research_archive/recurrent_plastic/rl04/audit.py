"""Post-run evidence validation only; no rerun or model modification."""
import math,json,hashlib,pathlib,statistics
p=pathlib.Path(__file__).resolve().parent;r=json.loads((p/"results.json").read_text())
assert r.get("completed") and len(r["runs"])==12 and r["params"]==58754
arm_names=["recurrent","reset_control"];seeds=[7401,7402];rungs=[198,600,1200]
assert {(x["seed"],x["arm"],x["updates"]) for x in r["runs"]}=={(s,a,u) for s in seeds for a in arm_names for u in rungs}
for x in r["runs"]:
    assert x["calls"]==3*x["updates"];assert x["parameters"]==58754
    assert hashlib.sha256((p/x["checkpoint"]).read_bytes()).hexdigest()==x["checkpoint_sha256"]
    for split in ["dev","holdout"]:
        for d in x[split].values():
            assert d["n"]==256 and all(c/d["n"]==a for c,a in zip(d["correct"],d["accuracy"]))
summary={}
for arm in arm_names:
    summary[arm]={}
    for u in rungs:
        rows=[x for x in r["runs"] if x["arm"]==arm and x["updates"]==u];n=512
        entry={"mean_cumulative_train_seconds":statistics.mean(x["train_seconds_cumulative"] for x in rows)}
        for task in ["direct","onehop","twohop","ood"]:
            entry[task]={}
            for split in ["dev","holdout"]:
                counts=[sum(x[split][task]["correct"][d] for x in rows) for d in range(3)]
                entry[task][split]={"counts":counts,"n":n,"accuracy":[c/n for c in counts],"mean_loss":[statistics.mean(x[split][task]["loss"][d] for x in rows) for d in range(3)],"seed_final_accuracy":[x[split][task]["accuracy"][-1] for x in rows]}
        summary[arm][u]=entry
out={"schema":"RL04-TRM-POSTRUN-AUDIT","complete":True,"checkpoints":len(r["runs"]),"summary":summary,"notes":"All fixed rungs preserved; no holdout selection. Chance 0.125; OOD exclusion heuristic 1/7."}
(p/"AUDIT.json").write_text(json.dumps(out,indent=2))
for a in arm_names:
    for u in rungs:
        x=summary[a][u];print(a,u,"train",round(x["mean_cumulative_train_seconds"],2),"holdout third-pass",[(t,x[t]["holdout"]["counts"][-1],round(100*x[t]["holdout"]["accuracy"][-1],2)) for t in ["direct","onehop","twohop","ood"]])
