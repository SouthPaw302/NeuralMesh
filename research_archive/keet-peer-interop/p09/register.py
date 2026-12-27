from pathlib import Path
import sys,json,uuid,subprocess,shutil,tempfile
B=Path(__file__).resolve().parent; P=B.parent/'keet-p03'
rt=P/'nexus-checkpoint/GALACTIC_NEXUS_N01_N10_CHECKPOINT/reference-runtime/nexus'
for d in rt.iterdir():
 if d.is_dir():sys.path.insert(0,str(d))
from experiments import ExperimentLab
from lab_runtime import sha_file
native=P/'restored-native';project='repo-c002de2cbe26c588cc60'
prior=ExperimentLab(native,project,{}).verify_job('KEET-P08-7856f6d735')
files=['mailbox.py','test_mailbox.py','nexus-keet.service','nexus-keet-mailbox.service','github-qualification.yml','README.md']
src=B/'inputs.json';src.write_text(json.dumps({n:sha_file(B/n) for n in files},indent=2))
def backend(source,stage,spec):
 for n,h in json.loads(source.read_text()).items():assert sha_file(B/n)==h
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'research_archive/keet-peer-interop';root.mkdir(parents=True)
  for n in ('07','08','09'):
   shutil.copytree(B.parent/('keet-p'+n),root/('p'+n),ignore=shutil.ignore_patterns('__pycache__','receipt.json'))
  parts=[]
  for cwd,cmd in [('p07',['qualify.py']),('p07',['-m','unittest','-v','test_adapter.py','test_rpc.py']),('p08',['-m','unittest','-v','test_socket_rpc.py']),('p09',['-m','unittest','-v','test_mailbox.py'])]:
   p=subprocess.run([sys.executable,*cmd],cwd=root/cwd,capture_output=True,text=True,timeout=20)
   assert p.returncode==0,p.stderr
   parts.append(p.stdout+p.stderr)
  r=json.loads(parts[0]);assert len(r['checks'])==14 and all(r['checks'].values())
  assert 'Ran 6 tests' in parts[1] and 'Ran 7 tests' in parts[2] and 'Ran 3 tests' in parts[3]
  (stage/'qualification.log').write_text('\n'.join(parts))
 for n in files:shutil.copyfile(B/n,stage/n)
 return {'promoted':False,'p07_service_checks':14,'p07_adapter_tests':6,'p08_socket_contract_tests':7,'p09_mailbox_tests':3,'exact_repository_layout':True,'actual_keet_messages':0,'github_actions':0,'vercel_sandboxes':0,'external_workers':0,'live_host_deployed':False,'drive_sync_live_qualified':False,'github_workflow_dispatched':False}
lab=ExperimentLab(native,project,{'native-keet-stack':backend})
job='KEET-P09-'+uuid.uuid4().hex[:10];spec={'id':job,'backend':'native-keet-stack','input':sha_file(src),'parents':[prior['anchor']],'domain':'software','ram_bytes':64*1024**2,'disk_bytes':5*1024**2}
assert lab.submit(spec);r=lab.run(job,src);assert json.loads(json.dumps(r))==lab.verify_job(job)
(B/'receipt.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
