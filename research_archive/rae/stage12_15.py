"""Stages 12–15: bounded synthetic engineering qualification, not external replication."""
import os,sys,json,tempfile,uuid,time,itertools
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"research_archive/ldv-rsi")]
from neural_mesh.rae import Task,Config,PublicBrain
from neural_mesh.rae_learning import ProtectedRecord,provision,snapshot,compact_state,run_strategy,correct,paired_decision,STRATEGIES
from neural_mesh.second_brain import initialize,connect,check
from neural_mesh.second_brain.maintenance import writer,source,knowledge
from neural_mesh.second_brain.experience import append_batch,known_artifacts
from neural_mesh.mesh import save,load,digest
from stage08 import runtime,generate,EXECUTOR_SHA,VERIFIER_SHA,sha

OUT=Path("rae-12-15");OUT.mkdir(exist_ok=True)
DB=Path("rae-synthetic.sqlite3")
PROJECT="rae"
RUN=os.environ["GITHUB_RUN_ID"];COMMIT=os.environ["GITHUB_SHA"]
MODEL=os.environ["MODEL_SHA"]
assert MODEL==EXECUTOR_SHA
prior=load("rae-stage11-evidence/report.json")
assert str(prior["run"])=="48944337353" and prior["commit"]=="637b18e1852a8b8171ab6c79b8a3462350275cc7"
assert prior["qualification"]=="interface_execution_pass" and prior["actual_model_calls"]==2
assert sha(ROOT/"research_archive/ldv-rsi/verifier.py")==VERIFIER_SHA
calls=[]

def infer(system,user,grammar=None):
    x=generate(system,user,42,0,grammar)
    calls.append({"system_sha256":x["system_sha256"],"user_sha256":x["user_sha256"],"output":x["output"],"tokens":x["tokens"],"seconds":x["seconds"]})
    with (OUT/"calls.jsonl").open("a") as f:f.write(json.dumps(calls[-1])+"\n")
    return x

def report(stage,**fields):
    r={"stage":stage,"run":RUN,"commit":COMMIT,"model_sha256":MODEL,**fields}
    save(OUT/f"stage{stage}.json",r);print(json.dumps(r,sort_keys=True),flush=True)
    return r

def init():
    initialize(DB)
    with closing(writer(DB)) as db,db:
        db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",(PROJECT,PROJECT,"NeuralMesh","public","main",None,0,"https://example.invalid","synthetic","now"))
        db.execute("INSERT INTO metadata VALUES(?,?)",("rae-synthetic-only","true"))

def stage12():
    before=len(calls)
    records=[ProtectedRecord("contract-a","Retain the original calibration record.","v1"),
             ProtectedRecord("dispatch-id","CAL-R72","v1"),
             ProtectedRecord("approval","Do not publish before approval.","v1")]
    snap=provision(DB,PROJECT,records)
    original="Team discussed refreshments, meeting arrangements and a pending calibration. A long discussion concerned room lighting and scheduling. Only the calibration follow-up remains."
    working=original;history=[]
    for i in range(3):
        out=compact_state(DB,PROJECT,snap["sha256"],working,infer)
        assert out["protected"]==snap
        working=out["working"];history.append({"cycle":i+1,"working":working,"protected_sha256":out["protected"]["sha256"]})
    assert snapshot(DB,PROJECT)==snap
    save(OUT/"protected-history.json",history)
    report(12,qualification="protected_memory_execution_pass",records=len(records),cycles=3,actual_model_calls=len(calls)-before,
           exact_protected_retention=1.0,checkpoint_sha256=snap["sha256"],
           limitation="Explicit caller-provisioned synthetic records; preservation by separation, not semantic extraction from arbitrary text.")

# Each case is (id, family, question, query, correct answer).
# Only question/query and retrieved public records enter model input.
# No answer keys or Stage 10 holdout inputs are passed to the proposer.
def arithmetic(prefix,values):
    return [(f"{prefix}-{i}","arithmetic",f"A shipment has {a} boxes with {b} items in each. {c} items are removed. How many remain? Return only the integer.","quantity",a*b-c)
            for i,(a,b,c) in enumerate(values)]
def evidence(prefix,values):
    rows=[]
    with closing(writer(DB)) as db,db:
        for i,(a,b) in enumerate(values):
            term=f"{prefix}station{i}"
            sid=source(db,PROJECT,"Synthetic verified measurement","https://example.invalid/rae/"+term,"current-v1","git","public")
            knowledge(db,PROJECT,sid,"experiment",term,f"{term}: verified count {a}, adjustment {b}.","verified-run")
            sid2=source(db,PROJECT,"Synthetic unverified measurement","https://example.invalid/rae/"+term+"/unverified","draft-v1","git","public")
            knowledge(db,PROJECT,sid2,"experiment",term,f"{term}: unverified draft count {a+13}, adjustment 0.","unverified")
            rows.append((f"{prefix}-{i}","evidence",f"Using the verified record for {term}, subtract the adjustment from the count. Return only the integer. If no verified record is available, return UNKNOWN.",term,a-b))
    return rows
def evaluate(case,cfg,strategy):
    k,family,q,query,expected=case
    r=run_strategy(Task(k,q,query),cfg,strategy,infer,PublicBrain(DB,PROJECT))
    return {"case":k,"family":family,"receipt":r,"correct":correct(r["output"],expected),"expected":expected}
def scores(rows):return {r["case"]:r["correct"] for r in rows}
BASELINE=Config("public-brain","full","direct")

def stage13():
    before=len(calls)
    tasks=arithmetic("learnmath",[(8,7,9),(12,5,11),(17,3,8)])+evidence("learnrecord",[(54,7),(81,13),(43,6)])
    rows=[evaluate(t,BASELINE,"none") for t in tasks]
    items=[]
    for i,r in enumerate(rows):
        task=tasks[i]
        rid=str(uuid.uuid5(uuid.NAMESPACE_URL,f"rae:{RUN}:13:{r['case']}"))
        episode={"schema":"neuralmesh-experience-v1","id":rid,"occurredAt":int(time.time()*1000),
                 "origin":"runner","role":"reasoning","status":"completed" if r["correct"] else "rejected",
                 "question":task[2],"answer":r["receipt"]["output"]}
        items.append({"artifact":str(i+1),"experience":episode})
    first=append_batch(DB,items);second=append_batch(DB,items)
    assert first["inserted"]==6 and first["rejected"]==0 and second["duplicate"]==6 and second["inserted"]==0
    assert known_artifacts(DB)==[str(i+1) for i in range(6)]
    # Reopen via the existing read-only connection. Model answers stay classified
    # unverified, even when the experimental exact-answer evaluator passed.
    with connect(DB) as db:
        assert db.execute("SELECT value FROM metadata WHERE key='rae-synthetic-only'").fetchone()[0]=="true"
        persisted=db.execute("""SELECT e.request_id,e.status,k.confidence FROM experience_receipts e
            JOIN knowledge k ON k.id=e.knowledge_id ORDER BY e.request_id""").fetchall()
    assert len(persisted)==6 and all(x["confidence"]=="unverified" for x in persisted)
    by_id={x["request_id"]:x["status"] for x in persisted}
    history=[]
    for item,r in zip(items,rows):
        status=by_id[item["experience"]["id"]]
        assert status==("completed" if r["correct"] else "rejected")
        history.append({"family":r["family"],"outcome":status})
    save(OUT/"learning-trials.json",rows);save(OUT/"experience-outcomes.json",history)
    report(13,qualification="experience_replay_pass",actual_model_calls=len(calls)-before,journal_inserted=6,idempotent_replays=6,
           verified_correct=sum(x["correct"] for x in rows),journal_records_unverified_as_facts=True,
           limitation="Synthetic journal restored from disk within this runner; no owner database or cross-run learning claim.")
    return history

def stage14(history):
    before=len(calls)
    # Aggregate only verified outcome labels from persisted receipts. No individual answers.
    aggregate={f:{s:sum(x["family"]==f and x["outcome"]==s for x in history) for s in ("completed","rejected")} for f in ("arithmetic","evidence")}
    options=[s for s in STRATEGIES if s!="none"]
    grammar="root ::= "+" | ".join(json.dumps(s) for s in options)
    proposal=infer("Select exactly one reusable strategy ID from the allowed choices. Choose based on observed failure counts, not a particular answer.",
                   json.dumps({"verified_outcomes":aggregate,"allowed":{s:STRATEGIES[s] for s in options}}),grammar)["output"]
    assert proposal in options
    tasks=arithmetic("transfermath",[(14,6,17),(9,8,12),(23,4,19)])+evidence("transferrecord",[(66,9),(94,18),(57,21)])
    # Fixed paired transfer set, separate from the learning episodes.
    old=[];new=[]
    for i,t in enumerate(tasks):
        if i%2==0:
            old.append(evaluate(t,BASELINE,"none"));new.append(evaluate(t,BASELINE,proposal))
        else:
            new.append(evaluate(t,BASELINE,proposal));old.append(evaluate(t,BASELINE,"none"))
    decision=paired_decision([t[0] for t in tasks],scores(old),scores(new),1)
    selected=proposal if decision["verdict"]=="keep" else "none"
    save(OUT/"strategy-transfer.json",{"baseline":old,"candidate":new,"decision":decision,"selected":selected})
    report(14,qualification="strategy_transfer_execution_pass",actual_model_calls=len(calls)-before,proposed_strategy=proposal,
           accepted_strategy=selected,improvement_demonstrated=selected!="none",decision=decision,
           limitation="Allowlisted reusable strategy selection; six synthetic transfer cases, not free-form reasoning-skill induction.")
    return selected,aggregate,decision

def stage15(strategy,aggregate,strategy_decision):
    before=len(calls)
    # Fixed baseline uses verified retrieval, not a deliberately disabled memory system.
    configs={f"C{i}":Config(*x) for i,x in enumerate(itertools.product(("public-brain","none"),("full","bounded"),("direct","evidence")))}
    assert configs["C0"]==BASELINE
    allowed=[k for k in configs if k!="C0"];selected=[]
    for i in range(4):
        pool=[k for k in allowed if k not in selected]
        grammar="root ::= "+" | ".join(json.dumps(k) for k in pool)
        proposal=infer("Select exactly one allowed harness configuration ID for testing. Do not propose code.",
            json.dumps({"objective":"Improve exact answer accuracy without regressions. Explore retrieval, context budget and reasoning policy.",
                        "prior_outcomes":aggregate,"strategy_transfer":strategy_decision,"active_strategy":strategy,
                        "allowed":{k:vars(configs[k]) for k in pool},"already_selected":selected}),grammar)["output"]
        assert proposal in pool;selected.append(proposal)
    tasks=arithmetic("composemath",[(16,7,19),(19,6,23),(25,3,11),(13,9,27),(21,5,14),(17,8,29)])+evidence("composerecord",[(96,17),(123,24),(85,12),(77,19),(62,8),(145,31)])
    arms=["C0"]+selected
    outputs={a:[] for a in arms}
    # Rotate arm order per case, same model, seeds, task and output limit.
    for i,t in enumerate(tasks):
        order=arms[i%len(arms):]+arms[:i%len(arms)]
        for arm in order:outputs[arm].append(evaluate(t,configs[arm],strategy))
    ids=[t[0] for t in tasks]
    comparisons={k:paired_decision(ids,scores(outputs["C0"]),scores(outputs[k]),4) for k in selected}
    winners=sorted((k for k in selected if comparisons[k]["verdict"]=="keep"),key=lambda k:(-comparisons[k]["paired"]["delta"],k))
    winner=winners[0] if winners else "C0"
    save(OUT/"composition-trials.json",{"configs":{k:vars(configs[k]) for k in arms},"strategy":strategy,"outputs":outputs,"comparisons":comparisons,"accepted":winner})
    report(15,qualification="composition_search_execution_pass",actual_model_calls=len(calls)-before,
           candidate_compositions=4,development_cases=len(tasks),executor_calls=len(tasks)*len(arms),accepted_composition=winner,
           improvement_demonstrated=winner!="C0",comparisons=comparisons,
           limitation="One bounded search generation; same-run synthetic development tests; no production promotion or external validation.")

init()
with runtime(OUT/"runtime"):
    stage12()
    history=stage13()
    strategy,aggregate,decision=stage14(history)
    stage15(strategy,aggregate,decision)
report(0,qualification="rae_12_15_execution_pass",completed_stages=[12,13,14,15],
       total_actual_model_calls=len(calls),db_integrity=check(DB),
       limitations=["Synthetic records only","No owner data","No model weight updates","New benchmark, no Stage 10 retuning"])
