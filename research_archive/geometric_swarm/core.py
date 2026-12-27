"""Typed geometric claim mesh. Pure domain logic; no model output is executable."""
from __future__ import annotations
import ast, hashlib, json, math, sqlite3, statistics, time, uuid
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

MAX_HOPS=3
RETRIES=2
WEIGHTS=(.65,.20,.15)
ROLES=("D","S","F","C")
NAMESPACE=uuid.UUID("62cb3b92-50d0-4738-a316-fef8874aa832")
class Reject(ValueError): pass
def require(ok,msg):
    if not ok: raise Reject(msg)
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def strict_load(s):
    def pairs(a):
        d={}
        for k,v in a:
            require(k not in d,"duplicate JSON key")
            d[k]=v
        return d
    def bad(x):raise Reject("nonfinite JSON")
    return json.loads(s,object_pairs_hook=pairs,parse_constant=bad)
def uid(x):return str(uuid.uuid5(NAMESPACE,canonical(x)))
def normalized(a):return canonical(a)
def check_uuid(s): 
    try:return str(uuid.UUID(s))==s
    except (ValueError,TypeError,AttributeError):return False

@dataclass(frozen=True)
class Node:
    id:str
    role:str
    index:int
    profile:str
    model:str
    @property
    def key(self):return f"{self.role}:{self.index}:{self.profile}:{self.model}"

PROFILES={
    "D": ["quantities","source","schema","constraints","plan","alternate"],
    "S": ["compute","extract","transform","expression","direct","alternative","careful","independent","minimal","crosscheck"],
    "F": ["arithmetic-audit","source-audit","contract-audit","counterexample"]
}
def pools(rename=None):
    out=[]
    for role,n in [("D",6),("S",10),("F",4)]:
        for i in range(n):
            ident=f"{role.lower()}{i}"
            model="coder" if (role=="S" and i in (0,2,3,5,8)) or (role=="F" and i in (0,2)) else "worker"
            out.append(Node(rename.get(ident,ident) if rename else ident,role,i,PROFILES[role][i],model))
    out.append(Node(rename.get("cortex","cortex") if rename else "cortex","C",0,"readout","cortex"))
    return tuple(out)

class Topology:
    """Layered ring-plus-shortcuts. Directed acyclic execution, not claimed WS statistical small-world."""
    def __init__(self,nodes=None):
        nodes=tuple(nodes or pools())
        self.nodes={n.id:n for n in nodes}
        require(len(self.nodes)==21,"unique nodes")
        self.roles={r:sorted((n for n in nodes if n.role==r),key=lambda n:n.index) for r in ROLES}
        require([len(self.roles[r]) for r in ROLES]==[6,10,4,1],"pool cardinality")
        self.edges=set()
        for d in self.roles["D"]:
            for j in {d.index%10,(d.index+1)%10,(d.index+4)%10}:
                s=self.roles["S"][j];self.edges.add((d.id,s.id))
                for k in {s.index%4,(s.index+1)%4,(s.index+3)%4}:
                    f=self.roles["F"][k];self.edges.update(((s.id,f.id),(d.id,f.id)))
        for f in self.roles["F"]:self.edges.add((f.id,self.roles["C"][0].id))
        require(all(ROLES.index(self.nodes[a].role)<ROLES.index(self.nodes[b].role) for a,b in self.edges),"cycle")
    def triangles(self,d=None):
        return [(a,b,c) for a in self.roles["D"] if d is None or a==d for b in self.roles["S"] for c in self.roles["F"]
                if (a.id,b.id) in self.edges and (b.id,c.id) in self.edges and (a.id,c.id) in self.edges]
    def valid(self,d,s,f):
        return all((a,b) in self.edges for a,b in [(d,s),(s,f),(d,f)])
    def describe(self):
        adj={x:set() for x in self.nodes}
        for a,b in self.edges:adj[a].add(b);adj[b].add(a)
        distances=[]
        for a in adj:
            dd={a:0};queue=[a]
            for u in queue:
                for v in adj[u]:
                    if v not in dd:dd[v]=dd[u]+1;queue.append(v)
            require(len(dd)==len(adj),"disconnected projection")
            distances.extend(v for k,v in dd.items() if k!=a)
        return {"nodes":21,"logical_workers":20,"edges":len(self.edges),"triangles":len(self.triangles()),
                "undirected_mean_path":statistics.mean(distances),"max_dag_hops":MAX_HOPS}

def envelope(run,task,node,revision,payload,parents=(),lineage=None,attempt=0,confidence=.5,symbolic=False):
    lineage=list(lineage or [node.id]);typ=node.role
    data={"schema":"GS/claim/1","run_id":run,"task_id":task,"role":typ,"node_id":node.id,"profile":node.profile,
          "model_revision":revision,"attempt":attempt,"lineage_hops":lineage,
          "parents":sorted(p["envelope_hash"] for p in parents),"payload":payload,"payload_hash":digest(payload),
          "confidence_score":confidence,"symbolic_verified":symbolic}
    data["claim_id"]=uid([run,task,typ,node.id,attempt,data["parents"],data["payload_hash"]])
    return {**data,"envelope_hash":digest(data)}

def validation(e):
    require(type(e) is dict and e.get("schema")=="GS/claim/1","invalid envelope")
    fields={"schema","run_id","task_id","role","node_id","profile","model_revision","attempt","lineage_hops","parents","payload","payload_hash","confidence_score","symbolic_verified","claim_id","envelope_hash"}
    require(set(e)==fields,"schema fields")
    require(check_uuid(e["claim_id"]) and check_uuid(e["run_id"]),"uuid")
    require(e["role"] in ROLES and type(e["attempt"]) is int and 0<=e["attempt"]<=RETRIES,"role or retry")
    require(all(type(e[k]) is str and 0<len(e[k])<=200 for k in ["task_id","node_id","profile","model_revision"]),"identifiers")
    require(type(e["lineage_hops"]) is list and len(e["lineage_hops"])==ROLES.index(e["role"])+1 and len(e["lineage_hops"])<=MAX_HOPS+1,"lineage hop count")
    require(len(set(e["lineage_hops"]))==len(e["lineage_hops"]) and e["lineage_hops"][-1]==e["node_id"],"lineage repeated or wrong terminus")
    require(type(e["parents"]) is list and e["parents"]==sorted(set(e["parents"])),"parent ordering/duplicates")
    require(all(type(x) is str and len(x)==64 for x in e["parents"]),"parent hash")
    require(type(e["confidence_score"]) in (float,int) and math.isfinite(e["confidence_score"]) and 0<=e["confidence_score"]<=1,"confidence")
    require(type(e["symbolic_verified"]) is bool and type(e["payload"]) is dict and len(canonical(e["payload"]).encode())<=24000,"payload")
    require(digest(e["payload"])==e["payload_hash"],"payload tamper")
    expected=uid([e["run_id"],e["task_id"],e["role"],e["node_id"],e["attempt"],e["parents"],e["payload_hash"]])
    require(expected==e["claim_id"] and digest({k:v for k,v in e.items() if k!="envelope_hash"})==e["envelope_hash"],"claim digest")
    return e

def bounded_expr(expr,values):
    require(type(expr) is str and len(expr)<=150,"expression length")
    tree=ast.parse(expr,mode="eval")
    require(sum(1 for _ in ast.walk(tree))<=30,"AST size")
    def walk(n):
        if type(n) is ast.Expression:return walk(n.body)
        if type(n) is ast.Constant:
            require(type(n.value) is int and abs(n.value)<=10000,"constant")
            return n.value
        if type(n) is ast.Name:
            require(n.id in values,"unknown variable");return values[n.id]
        if type(n) is ast.UnaryOp and type(n.op) in (ast.USub,ast.UAdd):return -walk(n.operand) if type(n.op) is ast.USub else walk(n.operand)
        if type(n) is ast.BinOp and type(n.op) in (ast.Add,ast.Sub,ast.Mult,ast.FloorDiv,ast.Mod):
            a,b=walk(n.left),walk(n.right)
            require(abs(a)<=10**8 and abs(b)<=10**8,"operand limit")
            if type(n.op) is ast.Add:v=a+b
            elif type(n.op) is ast.Sub:v=a-b
            elif type(n.op) is ast.Mult:v=a*b
            elif type(n.op) is ast.FloorDiv:v=a//b
            else:v=a%b
            require(abs(v)<=10**8,"result limit");return v
        raise Reject("unsupported AST node")
    return walk(tree)

def checker(task,answer,blind=False):
    """Verification uses supplied typed inputs; never executes model-authored code."""
    k=task["kind"];s=task.get("spec",{})
    try:
        if k=="arithmetic":
            expected=bounded_expr(s["expression"],s["values"])
            return type(answer) is int and answer==expected
        if k=="extract":
            expected=s["record"][s["field"]]
            return type(answer) is type(expected) and answer==expected
        if k=="schema":
            expected={dest:s["record"][src] for dest,src in s["mapping"].items()}
            return type(answer) is dict and canonical(answer)==canonical(expected)
        if k=="expression":
            cases=s["blind_tests"] if blind else s["visible_tests"]
            return all(bounded_expr(answer,v)==bounded_expr(s["reference"],v) for v in cases)
        return None
    except (Reject,KeyError,TypeError,SyntaxError,ZeroDivisionError,OverflowError,ValueError):return False

class Bus:
    """SQLite append-only claim journal with parent closure, independent verification and deterministic replay."""
    def __init__(self,path,topology,tasks,run,model_revisions=None):
        self.db=sqlite3.connect(path);self.db.execute("pragma journal_mode=WAL")
        self.db.execute("create table if not exists events(run text, task text, claim text, hash text primary key, body text not null, unique(run,task,claim))")
        self.top=topology;self.tasks={t["id"]:t for t in tasks};self.run=run;self.model_revisions=dict(model_revisions or {})
        self.db.commit()
    def get(self,h):
        row=self.db.execute("select body from events where hash=?",(h,)).fetchone()
        require(row is not None,"missing parent")
        return validation(strict_load(row[0]))
    def admit(self,e):
        validation(e);require(e["run_id"]==self.run and e["task_id"] in self.tasks,"run/task mismatch")
        n=self.top.nodes.get(e["node_id"]);require(n is not None and n.role==e["role"] and n.profile==e["profile"],"node mismatch")
        if self.model_revisions:require(e["model_revision"]==self.model_revisions.get(n.model),"pinned model revision mismatch")
        require([self.top.nodes.get(i).role if i in self.top.nodes else None for i in e["lineage_hops"]]==list(ROLES[:len(e["lineage_hops"])]),"lineage roles")
        pp=[self.get(h) for h in e["parents"]]
        require(all(p["run_id"]==e["run_id"] and p["task_id"]==e["task_id"] for p in pp),"cross-task parent")
        role=e["role"]; t=self.tasks[e["task_id"]]
        if role=="D":require(not pp and not e["symbolic_verified"],"decomposer cannot certify")
        if role=="S":
            require(len(pp)==1 and pp[0]["role"]=="D" and e["lineage_hops"]==pp[0]["lineage_hops"]+[e["node_id"]] and (pp[0]["node_id"],e["node_id"]) in self.top.edges and not e["symbolic_verified"],"solver parent")
        if role=="F":
            require(len(pp)==2 and {p["role"] for p in pp}=={"D","S"},"triangle parent closure")
            d=next(p for p in pp if p["role"]=="D");s=next(p for p in pp if p["role"]=="S")
            require(s["parents"]==[d["envelope_hash"]] and s["attempt"]==e["attempt"] and e["lineage_hops"]==s["lineage_hops"]+[e["node_id"]] and self.top.valid(d["node_id"],s["node_id"],e["node_id"]),"triangle lineage")
            require(e["payload"].get("answer_ref")==s["envelope_hash"],"falsifier answer reference mismatch")
            checked=checker(t,s["payload"].get("answer"))
            expected=checked is True
            require(e["symbolic_verified"]==expected and e["payload"].get("check")==checked,"untrusted verification flag")
            require(e["payload"].get("accepted")==bool(expected and e["payload"].get("verdict")=="pass"),"untrusted acceptance")
        if role=="C":
            require(len(pp)>=1 and all(p["role"]=="F" and p["symbolic_verified"] and p["payload"].get("accepted") is True for p in pp),"readout without verified quorum")
            f=next((p for p in pp if e["lineage_hops"]==p["lineage_hops"]+[e["node_id"]]),None)
            require(f is not None and (f["node_id"],e["node_id"]) in self.top.edges,"readout lineage")
            require(e["symbolic_verified"] and checker(t,e["payload"].get("answer")) is True,"readout introduced unsupported claim")
            require(e["payload"].get("claims")==sorted([p["envelope_hash"] for p in pp]),"readout references")
            accepted=[]
            for p in pp:
                s=next(self.get(h) for h in p["parents"] if self.get(h)["role"]=="S")
                require(checker(t,s["payload"].get("answer")) is True,"parent recomputation")
                accepted.append(s["payload"]["answer"])
            require(any(canonical(e["payload"]["answer"])==canonical(a) for a in accepted),"readout changed verified claim")
        try:
            self.db.execute("insert into events values(?,?,?,?,?)",(e["run_id"],e["task_id"],e["claim_id"],e["envelope_hash"],canonical(e)));self.db.commit()
        except sqlite3.IntegrityError:raise Reject("duplicate")
        return e
    def export(self):return [strict_load(x[0]) for x in self.db.execute("select body from events order by rowid")]
    def close(self):self.db.close()

class Adaptive:
    def __init__(self,records=None):self.records=records or {}
    def observe(self,node,ok,lat,tokens):
        r=self.records.setdefault(node.key,{"role":node.role,"model":node.model,"samples":[],"quarantine":False,"recovery":0})
        r["samples"].append([bool(ok),max(1.,float(lat)),max(1,int(tokens))]);r["samples"]=r["samples"][-32:]
        cohort=[v[1] for x in self.records.values() if x["role"]==node.role and x["model"]==node.model for v in x["samples"]]
        median=statistics.median(cohort)
        if len(r["samples"])>=5:
            recent=r["samples"][-3:]
            if sum(x[1]>2*median or not x[0] for x in recent)>=3:r["quarantine"]=True;r["recovery"]=0
            elif r["quarantine"]:
                r["recovery"]+=int(ok and lat<=2*median)
                if r["recovery"]>=2:r["quarantine"]=False
    def score(self,node):
        r=self.records.get(node.key,{"samples":[],"quarantine":False});v=r["samples"]
        reliability=(1+sum(x[0] for x in v))/(2+len(v))
        cohort=[z for p in self.records.values() if p["role"]==node.role and p["model"]==node.model for z in p["samples"]]
        latency=statistics.median(x[1] for x in cohort) if cohort else 1.
        cost=statistics.median(x[2] for x in cohort) if cohort else 1.
        l=statistics.median(x[1] for x in v)/latency if v else 1.;c=statistics.median(x[2] for x in v)/cost if v else 1.
        return WEIGHTS[0]*reliability+WEIGHTS[1]/(1+l)+WEIGHTS[2]/(1+c)-(1 if r["quarantine"] else 0)
    def pick(self,top,index,attempt,adaptive,used):
        ts=top.triangles()
        if not adaptive:
            d=top.roles["D"][index%6]
            eligible=top.triangles(d);offset=(index//6+index+attempt)%len(eligible)
            ordered=eligible[offset:]+eligible[:offset]
        else:
            ordered=sorted(ts,key=lambda t:(-sum(self.score(n) for n in t),tuple(n.key for n in t)))
        for t in ordered:
            if tuple(n.key for n in t) not in used and all(not self.records.get(n.key,{}).get("quarantine",False) for n in t):return t
        return next((t for t in ordered if tuple(n.key for n in t) not in used),None)

def aggregate(answers):
    """Return canonical plurality with a deterministic content-key tie break."""
    counts={}
    for a in answers:
        k=canonical(a);counts[k]=counts.get(k,0)+1
    return strict_load(sorted(counts,key=lambda k:(-counts[k],k))[0]) if counts else None

class LeaseBook:
    """Local coordinator leases with generation fencing; deadlines are monotonic."""
    def __init__(self,capacity=4,clock=time.monotonic):
        self.capacity=capacity;self.clock=clock;self.active={};self.generations={}
    def acquire(self,key,ttl=120):
        now=self.clock(); self.expire()
        require(key not in self.active,"active duplicate lease")
        require(len(self.active)<self.capacity,"capacity")
        generation=self.generations.get(key,0)+1;self.generations[key]=generation
        lease=(key,generation,now+ttl);self.active[key]=lease;return lease
    def expire(self):
        now=self.clock()
        for k,l in list(self.active.items()):
            if l[2]<=now:del self.active[k]
    def valid(self,l):
        self.expire();return self.active.get(l[0])==l
    def finish(self,l):
        require(self.valid(l),"expired or stale lease");del self.active[l[0]]
