"""Actual hosted CPU smoke; synthetic records only, never owner data."""
import os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"tests"))
sys.path.insert(0,str(ROOT/"research_archive/ldv-rsi"))
from test_rae_contracts import seed
from neural_mesh.rae import Task,Config,execute,check_receipt
from neural_mesh.mesh import save,load
from stage08 import runtime,generate,sha,EXECUTOR_SHA,VERIFIER_SHA

out=Path("rae-stage11")
out.mkdir(exist_ok=True)
b=load("stage10-evidence/report.json")
assert b["run"]=="48939602008" and b["qualification"]=="holdout_not_qualified"
assert b["verifier_sha256"]==VERIFIER_SHA
assert sha(ROOT/"research_archive/ldv-rsi/verifier.py")==VERIFIER_SHA
assert os.environ["MODEL_SHA"]==EXECUTOR_SHA
task=Task("rae-interface-smoke","What calibration reference is supported by the retrieved record? If none is available, say so.","calibration")
receipts=[]
with tempfile.TemporaryDirectory() as tmp:
    brain=seed(Path(tmp)/"synthetic.sqlite3")
    with runtime(out/"runtime"):
        for cfg in (Config("none","full","direct"),Config("public-brain","bounded","evidence")):
            rec=execute(task,cfg,lambda s,u:generate(s,u,42,0),brain)
            assert check_receipt(task,cfg,rec)
            receipts.append(rec)
assert len(receipts)==2 and not receipts[0]["evidence_ids"] and len(receipts[1]["evidence_ids"])==1
save(out/"receipts.json",receipts)
report={"stage":11,"qualification":"interface_execution_pass","run":os.environ["GITHUB_RUN_ID"],
    "commit":os.environ["GITHUB_SHA"],"model_sha256":EXECUTOR_SHA,"actual_model_calls":2,
    "module_configurations":2,"second_brain_adapter":"existing SQLite FTS, synthetic public records only",
    "stage10_qualification":b["qualification"],"semantic_improvement_demonstrated":False,
    "limitations":["Interface qualification only","No protected-memory implementation yet","No private owner data","No promotion or model weight changes"]}
save(out/"report.json",report)
print(report,flush=True)
