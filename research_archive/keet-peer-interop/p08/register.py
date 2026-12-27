from pathlib import Path
import sys,json,uuid,subprocess,shutil
B=Path(__file__).resolve().parent;P=B.parent/'keet-p03'
rt=P/'nexus-checkpoint/GALACTIC_NEXUS_N01_N10_CHECKPOINT/reference-runtime/nexus'
for d in rt.iterdir():
 if d.is_dir():sys.path.insert(0,str(d))
from experiments import ExperimentLab
from lab_runtime import sha_file
native=P/'restored-native';project='repo-c002de2cbe26c588cc60'
prior=ExperimentLab(native,project,{}).verify_job('KEET-P07-7d3ac74340')
files=['socket_rpc.py','run_service.py','test_socket_rpc.py','README.md']
src=B/'inputs.json';src.write_text(json.dumps({n:sha_file(B/n) for n in files},indent=2))
def backend(source,stage,spec):
 for n,h in json.loads(source.read_text()).items():assert sha_file(B/n)==h
 p=subprocess.run([sys.executable,'-m','unittest','-v','test_socket_rpc.py'],cwd=B,capture_output=True,text=True,timeout=10)
 assert p.returncode==0 and 'Ran 7 tests' in p.stderr
 regression=subprocess.run([sys.executable,'qualify.py'],cwd=B.parent/'keet-p07',capture_output=True,text=True,timeout=15)
 assert regression.returncode==0
 r=json.loads(regression.stdout);assert len(r['checks'])==14 and all(r['checks'].values())
 reg2=subprocess.run([sys.executable,'-m','unittest','-v','test_adapter.py','test_rpc.py'],cwd=B.parent/'keet-p07',capture_output=True,text=True,timeout=10)
 assert reg2.returncode==0 and 'Ran 6 tests' in reg2.stderr
 pre=subprocess.run([sys.executable,'run_service.py','--keet-app',str(Path.home()/'.local/opt/keet/squashfs-root/resources/app'),'--preflight-only'],cwd=B,capture_output=True,text=True,timeout=10)
 checks=json.loads(pre.stdout)
 (stage/'qualification.log').write_text(p.stderr+regression.stdout+reg2.stderr+pre.stdout)
 for n in files:shutil.copyfile(B/n,stage/n)
 return {'promoted':False,'wire_contract_tests':7,'prior_service_tests':20,'preflight':checks,'preflight_exit':pre.returncode,'live_keet_daemon_qualified':False,'actual_keet_messages':0,'github_actions':0,'vercel_sandboxes':0,'external_workers':0,'upstream_daemon_blob':'57e5590d2b3670042cd0bcc3b9ce373a8cce8fc0'}
lab=ExperimentLab(native,project,{'native-keet-readiness':backend})
job='KEET-P08-'+uuid.uuid4().hex[:10];spec={'id':job,'backend':'native-keet-readiness','input':sha_file(src),'parents':[prior['anchor']],'domain':'software','ram_bytes':64*1024**2,'disk_bytes':5*1024**2}
assert lab.submit(spec);r=lab.run(job,src);assert json.loads(json.dumps(r))==lab.verify_job(job)
(B/'receipt.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
