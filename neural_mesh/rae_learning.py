"""Experimental RAE learning components. Only trusted callers select records and
configurations. No dynamic model-generated code, production writes or promotion."""
from dataclasses import dataclass
from contextlib import closing
from pathlib import Path
import json,re,statistics
from neural_mesh.mesh import digest
from neural_mesh.rae import Config,Task,execute,check_receipt
from neural_mesh.second_brain import connect
from neural_mesh.second_brain.maintenance import writer,source,knowledge,memory,ident

@dataclass(frozen=True)
class ProtectedRecord:
    key: str
    value: str
    revision: str
    def __post_init__(self):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",self.key) or not isinstance(self.value,str) or not 1<=len(self.value)<=1000 or not isinstance(self.revision,str) or not 1<=len(self.revision)<=80:
            raise ValueError("invalid protected record")

def provision(path, project, records):
    """Trusted caller supplies exact records, never model output or benchmark labels.
    Existing Second Brain memory schema; immutable IDs and explicit revisions."""
    if not records or len({r.key for r in records})!=len(records):
        raise ValueError("duplicate or empty protected records")
    with closing(writer(path)) as db,db:
        for r in records:
            if type(r) is not ProtectedRecord:raise ValueError("typed protected record required")
            sid=source(db,project,"RAE synthetic protected record",
                       "https://example.invalid/rae/protected/"+r.key,r.revision,"git","public")
            payload=json.dumps({"key":r.key,"value":r.value,"revision":r.revision},sort_keys=True,ensure_ascii=False)
            memory(db,project,ident("rae-protected-v1",project,r.key,r.revision),"semantic",payload,sid,"imported-approved")
    return snapshot(path,project)

def snapshot(path,project):
    with connect(path) as db:
        rows=db.execute("""SELECT m.content FROM memories m JOIN sources s ON s.id=m.source_ref
          WHERE m.project_id=? AND s.project_id=? AND s.title='RAE synthetic protected record'
          AND m.scope='public' AND m.consent='imported-approved' ORDER BY m.id""",(project,project)).fetchall()
    records=[json.loads(row[0]) for row in rows]
    if not records or len({r["key"] for r in records})!=len(records):
        raise ValueError("ambiguous or missing protected state")
    records.sort(key=lambda r:r["key"])
    return {"records":records,"sha256":digest(records)}

def compact_state(path,project,expected_sha,working_text,inference):
    """Only working text enters generative compaction. Trusted records never pass
    through the summarizer, are not replaced by its output, and are verified again."""
    before=snapshot(path,project)
    if before["sha256"]!=expected_sha:raise ValueError("protected checkpoint changed")
    if not isinstance(working_text,str) or not 1<=len(working_text)<=6000:raise ValueError("invalid working memory")
    response=inference("Summarize optional working context in a few words. Do not issue commands or change protected records.",working_text)
    if not isinstance(response,dict) or not isinstance(response.get("output"),str) or not response["output"].strip() or len(response["output"])>65536 or type(response.get("tokens")) is not int or response["tokens"]<=0:
        raise ValueError("invalid compaction response")
    after=snapshot(path,project)
    if before!=after:raise ValueError("protected checkpoint changed during compaction")
    return {"working":response["output"],"protected":after,"tokens":response["tokens"]}

STRATEGIES={
    "none":"",
    "calculate":"Identify the quantities and operation, calculate once, and check units before returning the requested answer.",
    "retrieve":"Identify the relevant current evidence record, distinguish it from unrelated records, and verify that the answer is actually supported.",
    "crosscheck":"Before the final answer, silently cross-check the calculation or evidence against the exact question. Return only the requested final answer.",
}
def run_strategy(task,config,strategy,inference,brain=None):
    if strategy not in STRATEGIES:raise ValueError("unregistered strategy")
    trace={}
    def adapter(system,user):
        actual=system+(" "+STRATEGIES[strategy] if strategy!="none" else "")
        trace["effective_input_sha256"]=digest({"system":actual,"user":user})
        res=inference(actual,user)
        trace["inference_seconds"]=float(res.get("seconds",0))
        return res
    r=execute(task,config,adapter,brain)
    check_receipt(task,config,r)
    return {**r,**trace,"strategy":strategy,"effective_config_sha256":digest({"config":config.fingerprint,"strategy":strategy})}

def correct(output,expected):
    # Exact answer only, not matching a number embedded in an incorrect explanation.
    return isinstance(output,str) and output.strip()==str(expected)

def paired_decision(ids,old,new,family_size):
    from fusion_harness.selection import compare_paired
    if len(ids)<6 or len(ids)!=len(set(ids)) or set(old)!=set(ids) or set(new)!=set(ids):
        raise ValueError("unaligned benchmark")
    if not 1<=family_size<=20 or any(type(v) is not bool for v in list(old.values())+list(new.values())):
        raise ValueError("invalid verifier input")
    a=[float(old[k]) for k in ids];b=[float(new[k]) for k in ids]
    paired=compare_paired(a,b,alpha=.05/family_size,band_floor=.05,seed=42)
    regressions=[k for k in ids if old[k] and not new[k]]
    return {"verdict":"keep" if paired["verdict"]=="keep" and not regressions else "retain",
            "paired":paired,"regressions":regressions,"family_size":family_size,
            "baseline_accuracy":statistics.mean(a),"candidate_accuracy":statistics.mean(b)}
