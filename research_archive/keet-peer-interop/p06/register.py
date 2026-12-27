from pathlib import Path
import sys,json,uuid,shutil
B=Path(__file__).resolve().parent; P=B.parent/'keet-p03'
rt=P/'nexus-checkpoint/GALACTIC_NEXUS_N01_N10_CHECKPOINT/reference-runtime/nexus'
for d in rt.iterdir():
 if d.is_dir():sys.path.insert(0,str(d))
from experiments import ExperimentLab
from lab_runtime import sha_file
sys.path.insert(0,str(B))
from qualify import qualify
native=P/'restored-native';project='repo-c002de2cbe26c588cc60'
prior=ExperimentLab(native,project,{}).verify_job('KEET-P05-return-8f999b96')
src=B/'inputs.json';src.write_text(json.dumps({n:sha_file(B/n) for n in ['node.py','qualify.py']},indent=2))
def backend(source,stage,spec):
 for n,h in json.loads(source.read_text()).items():assert sha_file(B/n)==h
 r=qualify();(stage/'qualification.json').write_text(json.dumps(r,indent=2))
 for n in ['node.py','qualify.py']:shutil.copyfile(B/n,stage/n)
 return r
lab=ExperimentLab(native,project,{'native-listener-sender':backend})
job='KEET-P06-'+uuid.uuid4().hex[:10];spec={'id':job,'backend':'native-listener-sender','input':sha_file(src),'parents':[prior['anchor']],'domain':'software','ram_bytes':64*1024**2,'disk_bytes':5*1024**2}
assert lab.submit(spec);r=lab.run(job,src);assert json.loads(json.dumps(r))==lab.verify_job(job)
(B/'receipt.json').write_text(json.dumps(r,indent=2)); print(json.dumps(r,indent=2))
