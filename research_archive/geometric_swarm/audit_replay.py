"""Independent topology/lineage audit and explicit weighted vector-state replay.

This replay does not influence the already preregistered inference benchmark.
It tests deterministic higher-order message propagation on actual model packets.
"""
import argparse,copy,json,pathlib,random,tempfile,statistics,math
from core import *
from backends import EmbedCache
HERE=pathlib.Path(__file__).resolve().parent
def read(p):return json.loads(pathlib.Path(p).read_text())
def verify_and_replay(events,tasks,top,lock,cache,adaptive,db):
    import numpy as np
    if not events:return {"events":0,"accepted":0,"reads":0,"final_states":{}}
    run=events[0]["run_id"];bus=Bus(db,top,tasks,run,{m:lock[m]["repo"]+"@"+lock[m]["revision"] for m in ("worker","coder","cortex")});states={};vectors={};accepted=0;reads=0;new_stats=[]
    scope="geometric-state-audit"
    def unit(x):
        n=float(np.linalg.norm(x));return np.asarray(x/n,dtype=np.float32) if n>1e-8 else np.zeros(384,dtype=np.float32)
    try:
        for e in events:
            validation(e);n=top.nodes[e["node_id"]];expected=lock[n.model]["repo"]+"@"+lock[n.model]["revision"]
            require(e["model_revision"]==expected,"wrong pinned model revision")
            ps=[bus.get(h) for h in e["parents"]]
            if e["role"]=="F":
                s=next(x for x in ps if x["role"]=="S")
                require(e["payload"]["answer_ref"]==s["envelope_hash"],"falsifier answer reference")
                accepted+=int(e["payload"]["accepted"])
            if e["role"]=="C":reads+=1
            # The state vector is a common explicit text-mediated projection, never raw hidden layers.
            local={"role":e["role"],"profile":e["profile"],"value":{k:v for k,v in e["payload"].items()if k not in ("metric","answer_ref","claims")}}
            message=cache.encode(canonical(local),scope)
            # Every parent is independently validated. An accepted F is the only readout edge.
            aggregates=[]
            for p in sorted(ps,key=lambda x:(ROLES.index(x["role"]),top.nodes[x["node_id"]].key,x["payload_hash"])):
                src=top.nodes[p["node_id"]];require((src.id,n.id)in top.edges,"illegal geometric edge")
                if n.role=="C":require(p["role"]=="F" and p["payload"]["accepted"],"unverified readout message")
                w=max(.05,min(1.,(adaptive.score(src)+adaptive.score(n))/2))
                aggregates.append((w,vectors[p["envelope_hash"]]))
            agg=sum((w*v for w,v in aggregates),np.zeros(384,dtype=np.float32))/sum(w for w,v in aggregates) if aggregates else np.zeros(384,dtype=np.float32)
            # Epoch-specific state, retry independent: h_v^(t+1)=Normalize(.35*h_v + .65*Aggregate).
            h=unit(.35*message+.65*agg) if aggregates else unit(message)
            require(np.isfinite(h).all() and abs(float(np.linalg.norm(h))-1)<1e-4,"state normalization")
            vectors[e["envelope_hash"]]=h;states[(e["task_id"],n.key,e["attempt"],e["role"])]=h
            new_stats.append({"task":e["task_id"],"role":e["role"],"parents":len(ps),"normalized":True})
            bus.admit(e)
        return {"events":len(events),"accepted":accepted,"reads":reads,"final_states":states,"state_updates":new_stats}
    finally:bus.close()
def relabel_events(events,other,mapping):
    old_to_new={};out=[]
    for row in events:
        node=other.nodes[mapping[row["node_id"]]]
        ps=[old_to_new[h] for h in row["parents"]]
        v=copy.deepcopy(row["payload"])
        if row["role"]=="F":v["answer_ref"]=old_to_new[v["answer_ref"]]["envelope_hash"]
        if row["role"]=="C":v["claims"]=sorted(old_to_new[h]["envelope_hash"] for h in v["claims"])
        new=envelope(row["run_id"],row["task_id"],node,row["model_revision"],v,ps,[mapping[n] for n in row["lineage_hops"]],row["attempt"],row["confidence_score"],row["symbolic_verified"])
        old_to_new[row["envelope_hash"]]=new;out.append(new)
    return out
def main():
 p=argparse.ArgumentParser();p.add_argument("--cache",required=True);p.add_argument("--lock",required=True);p.add_argument("--out",required=True);a=p.parse_args();out=pathlib.Path(a.out);lock=read(a.lock)
 f=read(HERE/"fixtures.json");top=Topology();policy=read(out/"GS07-FROZEN-POLICY.json");adaptive=Adaptive(copy.deepcopy(policy["records"]));e=EmbedCache(a.cache,lock["embedding"],out/"audit-semantic.sqlite")
 # Each run is topologically ordered per task. Shuffle independent tasks; preserve DAG parent order.
 groups=[("calibration",f["calibration"],out/"GS07-CALIBRATION-EVENTS.json"),("fixed",f["holdout"],out/"GS09-fixed_triangles-EVENTS.json"),("adaptive",f["holdout"],out/"GS09-adaptive_triangles-EVENTS.json")]
 audits={}
 try:
  for name,tasks,fp in groups:
   events=read(fp);by={}
   for row in events:by.setdefault(row["task_id"],[]).append(row)
   keys=list(by);random.Random(82019).shuffle(keys);shuffled=[x for k in keys for x in by[k]]
   with tempfile.TemporaryDirectory() as tmp:
    first=verify_and_replay(events,tasks,top,lock,e,adaptive,pathlib.Path(tmp)/"a.sqlite")
    second=verify_and_replay(shuffled,tasks,top,lock,e,adaptive,pathlib.Path(tmp)/"b.sqlite")
    mapping={x:f"renamed-{i}" for i,x in enumerate(reversed(list(top.nodes)))}
    other=Topology(pools(mapping));relabeled=relabel_events(events,other,mapping)
    third=verify_and_replay(relabeled,tasks,other,lock,e,adaptive,pathlib.Path(tmp)/"c.sqlite")
   import numpy as np
   require(first["final_states"].keys()==second["final_states"].keys(),"state key mismatch")
   err=max((float(np.max(np.abs(v-second["final_states"][k])))for k,v in first["final_states"].items()),default=0.)
   require(err<1e-6,"arrival order changes aggregate")
   require(first["final_states"].keys()==third["final_states"].keys(),"relabeled keys")
   rename_err=max((float(np.max(np.abs(v-third["final_states"][k])))for k,v in first["final_states"].items()),default=0.)
   require(rename_err<1e-6,"node relabel changes states")
   audits[name]={"events":first["events"],"accepted_falsifiers":first["accepted"],"readouts":first["reads"],"state_updates":len(first["state_updates"]),"max_abs_state_difference":err,"max_abs_relabel_difference":rename_err,"pinned_model_lineage":True}
  raw=read(out/"GS09-RAW-RESULTS.json")
  require(all(x["tokens_out"]<=x["token_ceiling"] for x in raw),"token ceiling violation")
  report={"schema":"GS/higher-order-audit/1","runs":audits,"dimension":384,"geometric_update":"Normalize(.35 local text projection + .65 weighted parent aggregation)","all_token_ceilings_respected":True,"cache_hits":e.hit,"cache_misses":e.miss,"scope":"post-run deterministic replay, not used for preregistered policy decisions; no trained simplicial neural layers"}
  (out/"GS09-HIGHER-ORDER-AUDIT.json").write_text(json.dumps(report,indent=2)+"\n")
  print(json.dumps(report,indent=2))
 finally:e.close()
if __name__=="__main__":main()
