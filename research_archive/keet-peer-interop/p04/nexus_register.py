"""Register a returned synthetic worker result with the restored Nexus ledger."""
import sys,json,os,uuid,hashlib,shutil
from pathlib import Path
from bridge import verify_receipt
B=Path(__file__).resolve().parent
def register(runtime,native,project,parent,request_path,return_path,secret_path):
 for d in Path(runtime).iterdir():
  if d.is_dir():sys.path.insert(0,str(d))
 from experiments import ExperimentLab
 from lab_runtime import sha_file
 req=json.loads(Path(request_path).read_text())
 returned=json.loads(Path(return_path).read_text())
 key=bytes.fromhex(Path(secret_path).read_text())
 verified=verify_receipt(req,returned["receipt"],key)
 assert verified["status"]=="passed" and returned["journal_rows"]==1 and returned["replay_semantically_identical"] is True
 src=B/'nexus-input.json'
 src.write_text(json.dumps({"request":req,"returned":returned},indent=2))
 def backend(source,stage,spec):
  data=json.loads(source.read_text());r=verify_receipt(data["request"],data["returned"]["receipt"],key)
  assert r==verified
  (stage/'verified-worker-result.json').write_text(json.dumps(r,indent=2))
  return {"promoted":False,"worker_receipt_verified":True,"deduplicated":True,"peer_tests":r["result"]["passed_tests"],"roundtrip_ms":r["result"]["tests"]["hyperswarm-peer-discovery-and-encrypted-roundtrip"]["elapsed_ms"],"actual_keet_message_delivered":False,"backend":"authorized ephemeral Vercel worker","github_runner_minutes":0}
 lab=ExperimentLab(native,project,{"keet-bridge-receipt-verification":backend})
 job='KEET-P04-'+uuid.uuid4().hex[:10]
 spec={"id":job,"backend":"keet-bridge-receipt-verification","input":sha_file(src),"parents":[parent],"domain":"software","ram_bytes":64*1024**2,"disk_bytes":5*1024**2}
 assert lab.submit(spec);r=lab.run(job,src);assert json.loads(json.dumps(r))==lab.verify_job(job)
 (B/'nexus-p04-receipt.json').write_text(json.dumps(r,indent=2));return r
if __name__=="__main__":
 print(json.dumps(register(*sys.argv[1:]),indent=2))
