from pathlib import Path
import sys,os,json,time,hashlib,shutil,subprocess,uuid
base=Path(__file__).resolve().parent
for d in sorted((base/'native/source/nexus').iterdir()):
 if d.is_dir():sys.path.insert(0,str(d))
from lab_runtime import snapshot,verify_archive,sha_file
from experiments import ExperimentLab
boot=json.loads((base/'RL04-BOOT.json').read_text());root=base/'state-rl04'
name=sys.argv[1];assert name in ('rl04','rl05','rl06')
specpath=base/name/'native-input.json'
data=json.loads(specpath.read_text())
def execute(src,stage,spec):
 d=json.loads(src.read_text());p=base/name
 assert d['name']==name
 for n,h in d['input_sha256'].items():assert sha_file(p/n)==h,n
 env={**os.environ,'PYTHONPATH':str(base/'deps')+(':'+str(base/'attractor'/'licensed') if name=='rl06' else ''),'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2','TOKENIZERS_PARALLELISM':'false'}
 start=time.monotonic()
 log=p/'native-run.log'
 with log.open('w') as f:
  proc=subprocess.run([sys.executable,'-u',*d['argv']],cwd=p,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=600)
 shutil.copyfile(log,stage/'native-run.log')
 for n in d['input_sha256']:shutil.copyfile(p/n,stage/Path(n).name)
 outputs=[]
 for pat in d['output_globs']:
  for item in sorted(p.glob(pat)):
   if item.is_file() and not item.is_symlink():
    dest=stage/item.name
    if not dest.exists():shutil.copyfile(item,dest);outputs.append(item.name)
 good=proc.returncode==0 and all((p/f).is_file() for f in d['required'])
 return {'promoted':False,'experiment':name,'exit_code':proc.returncode,'completed':good,'seconds':time.monotonic()-start,'outputs':outputs,'prereg_commit':d['prereg_commit']}
lab=ExperimentLab(root,'nexus-integration',{'learnability-'+name:execute})
for r in boot['prior_jobs'].values():assert lab.verify_job(r['id'])['anchor']==r['anchor']
jid='RL-'+name+'-'+uuid.uuid4().hex[:10]
spec={'id':jid,'backend':'learnability-'+name,'input':sha_file(specpath),'parents':[boot['checkpoint']['anchor'],boot['parent_checkpoint']],'domain':'science','ram_bytes':512*1024**2,'disk_bytes':64*1024**2}
assert lab.submit(spec)
print(jid,flush=True)
r=lab.run(jid,specpath)
assert r==lab.verify_job(jid)
(base/name/'NEXUS-RECEIPT.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r),flush=True)
