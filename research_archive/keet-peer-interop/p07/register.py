from pathlib import Path
import sys,json,uuid,shutil,subprocess
B=Path(__file__).resolve().parent;P=B.parent/'keet-p03'
rt=P/'nexus-checkpoint/GALACTIC_NEXUS_N01_N10_CHECKPOINT/reference-runtime/nexus'
for d in rt.iterdir():
 if d.is_dir():sys.path.insert(0,str(d))
sys.path.insert(0,str(B))
from experiments import ExperimentLab
from lab_runtime import sha_file
from qualify import qualify
native=P/'restored-native';project='repo-c002de2cbe26c588cc60'
prior=ExperimentLab(native,project,{}).verify_job('KEET-P06-331c46436d')
src=B/'inputs.json';files=['p04_bridge.py','p06_node.py','service.py','qualify.py','keet_adapter.py','jsonl_rpc.py','run_keet_service.py','test_adapter.py','test_rpc.py']
src.write_text(json.dumps({n:sha_file(B/n) for n in files},indent=2))
def backend(source,stage,spec):
 for n,h in json.loads(source.read_text()).items():assert sha_file(B/n)==h
 r=qualify();p=subprocess.run([sys.executable,'-m','unittest','-v','test_adapter.py','test_rpc.py'],cwd=B,capture_output=True,text=True,timeout=10)
 assert p.returncode==0
 (stage/'adapter-test.log').write_text(p.stdout+p.stderr)
 r.update(adapter_contract_tests=6,live_keet_daemon_qualified=False,local_service_tests=len(r['checks']))
 for n in files:shutil.copyfile(B/n,stage/n)
 return r
lab=ExperimentLab(native,project,{'native-service-bridge':backend})
job='KEET-P07-'+uuid.uuid4().hex[:10];spec={'id':job,'backend':'native-service-bridge','input':sha_file(src),'parents':[prior['anchor']],'domain':'software','ram_bytes':64*1024**2,'disk_bytes':5*1024**2}
assert lab.submit(spec);r=lab.run(job,src);assert json.loads(json.dumps(r))==lab.verify_job(job)
(B/'receipt.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
