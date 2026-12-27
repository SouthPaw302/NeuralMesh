"""Separate deterministic certification from provisional semantic agreement."""
from __future__ import annotations
import sys,pathlib,sqlite3,time,math
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent))
from core import *
DET="deterministic/gs2-v1"
LABELS={"supported","contradicted","insufficient"}
def topology():
    old=pools()
    return Topology([Node(n.id,n.role,n.index,n.profile,"cortex" if n.role=="F" else n.model)for n in old])
def solve_hard(t):
    s=t["spec"];k=t["kind"]
    if k=="arithmetic":
        v=s["values"];a,b,c=(v["a"],v["b"],v["c"]);require(all(type(x)is int and abs(x)<=100000 for x in (a,b,c)),"integer")
        op=s["operation"]
        if op=="remaining":return a*b-c
        if op=="sum_product":return (a+b)*c
        if op=="difference_product":return (a-b)*c
        raise Reject("unknown operation")
    if k=="expression":
        expressions={"scale_subtract":"4*x-y","square_add":"x*x+y","difference_scale":"(x-y)*5"}
        require(s["operation"] in expressions,"unknown expression operation")
        return expressions[s["operation"]]
    if k=="schema":
        require(type(s["record"])is dict and type(s["mapping"])is dict and set(s["mapping"].values())<=set(s["record"]),"mapping")
        return {dst:s["record"][src]for dst,src in s["mapping"].items()}
    if k=="extract":return s["record"][s["field"]]
    raise Reject("not a typed deterministic task")
def structured_semantic(t,x):
    if type(x)is not dict or set(x)!={"answer","evidence"}:return False
    a=x["answer"];ids=x["evidence"]
    return type(a)is str and a in LABELS and type(ids)is list and all(type(z)is str and z in t["sources"] for z in ids) and len(ids)==len(set(ids)) and (a=="insufficient" or bool(ids))
def semantic_agreement(t,candidate,judge):
    return structured_semantic(t,candidate) and structured_semantic(t,judge) and candidate["answer"]==judge["answer"]
def independent_correct(t,x,gold):
    if not structured_semantic(t,x):return False
    if x["answer"]!=gold["answer"]:return False
    # Source claims must cite at least one relevant authored evidence ID; no gold in runtime holdout.
    return x["answer"]=="insufficient" or bool(set(x["evidence"])&set(gold["evidence"]))
def revision(lock,node):return lock[node.model]["repo"]+"@"+lock[node.model]["revision"]

class Ledger:
    def __init__(self,path,top,tasks,run,lock):
        self.db=sqlite3.connect(path);self.db.execute("pragma journal_mode=WAL")
        self.db.execute("create table if not exists events(hash text primary key,claim text unique,body text not null)")
        self.top=top;self.tasks={t["id"]:t for t in tasks};self.run=run;self.lock=lock;self.db.commit()
    def get(self,h):
        r=self.db.execute("select body from events where hash=?",(h,)).fetchone();require(r is not None,"missing parent");return validation(strict_load(r[0]))
    def admit(self,e):
        validation(e);require(e["run_id"]==self.run and e["task_id"] in self.tasks,"task binding")
        t=self.tasks[e["task_id"]];role=e["role"];p=e["payload"];n=self.top.nodes.get(e["node_id"]);require(n is not None and n.role==role and n.profile==e["profile"],"node binding")
        hard=t["kind"]!="semantic";mode="deterministic_verified" if hard else "semantic_supported"
        expected=DET if hard or role=="C" else revision(self.lock,n)
        require(e["model_revision"]==expected,"model binding")
        require([self.top.nodes[x].role for x in e["lineage_hops"]]==list(ROLES[:len(e["lineage_hops"])]),"lineage roles")
        pp=[self.get(h)for h in e["parents"]];require(all(x["task_id"]==e["task_id"] and x["run_id"]==e["run_id"] and x["attempt"]==e["attempt"]for x in pp),"lineage binding")
        if role=="D":require(not pp and not e["symbolic_verified"],"D cannot verify")
        if role=="S":
            require(len(pp)==1 and pp[0]["role"]=="D" and e["lineage_hops"]==pp[0]["lineage_hops"]+[n.id] and (pp[0]["node_id"],n.id)in self.top.edges and not e["symbolic_verified"],"S lineage")
        if role=="F":
            require(len(pp)==2 and {x["role"] for x in pp}=={"D","S"},"triangle closure")
            d=next(x for x in pp if x["role"]=="D");s=next(x for x in pp if x["role"]=="S")
            require(s["parents"]==[d["envelope_hash"]] and p["answer_ref"]==s["envelope_hash"] and self.top.valid(d["node_id"],s["node_id"],n.id) and e["lineage_hops"]==s["lineage_hops"]+[n.id],"triangle link")
            valid=checker(t,s["payload"].get("answer"))is True if hard else semantic_agreement(t,s["payload"].get("answer"),p.get("independent_judge"))
            require(p.get("accepted") is valid and e["symbolic_verified"]==bool(hard and valid) and p.get("verification_class")==mode,"gate mismatch")
            require(not hard or p.get("independent_judge") is None,"no LLM falsifier for deterministic tasks")
        if role=="C":
            require(len(pp)==1 and pp[0]["role"]=="F" and pp[0]["payload"].get("accepted")is True and e["lineage_hops"]==pp[0]["lineage_hops"]+[n.id] and (pp[0]["node_id"],n.id)in self.top.edges,"readout without verified triangle")
            f=pp[0];s=self.get(f["payload"]["answer_ref"])
            require(canonical(p["answer"])==canonical(s["payload"]["answer"]) and p["claim"]==f["envelope_hash"],"readout altered answer")
            require(e["symbolic_verified"]==hard and p["verification_class"]==mode,"readout label")
        try:self.db.execute("insert into events values(?,?,?)",(e["envelope_hash"],e["claim_id"],canonical(e)));self.db.commit()
        except sqlite3.IntegrityError:raise Reject("duplicate event")
        return e
    def export(self):return [strict_load(x[0])for x in self.db.execute("select body from events order by rowid")]
    def close(self):self.db.close()
