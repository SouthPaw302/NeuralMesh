"""Fixed proof worker. Does not accept shell commands, URLs, tokens, or real contacts."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
from bridge import *
ROOT=Path(__file__).resolve().parent
def run(req,db,key,execute):
    validate_request(req,key,fixture_hash(ROOT))
    owned,old=claim(db,req)
    if not owned:
        return old or receipt(req,key,"indeterminate",{"reason":"previous claim has no receipt; no retry"})
    try:
        result=execute()
        status="passed" if result["native_exit"]==0 and result["passed_tests"]==5 else "failed"
    except Exception as e:
        result={"reason":type(e).__name__};status="indeterminate"
    r=receipt(req,key,status,result);finish(db,req,r);return r
def execute():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"proof.json"
        native=subprocess.run(["node",str(ROOT/"native-proof.cjs"),str(Path(d)/"state"),str(p)],cwd=ROOT,capture_output=True,timeout=45)
        data=json.loads(p.read_text())
        tests=data.get("tests",{})
        return {"native_exit":native.returncode,"passed_tests":sum(v.get("pass") is True for v in tests.values()),"tests":tests,"elapsed_ms":data.get("elapsed_ms"),"error_present":bool(data.get("error")),"test_scope":"private loopback DHT; no real Keet room"}
if __name__=="__main__":
    request=json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps(run(request,sys.argv[2],key_from_env(),execute)))
