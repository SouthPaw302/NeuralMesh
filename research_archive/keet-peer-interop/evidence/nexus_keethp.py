from pathlib import Path
import json,hashlib,sys,subprocess,shutil,uuid,time,os,tempfile
B=Path(__file__).resolve().parent; parent=B.parent/'v2'; rt=next((parent/'nexus-checkpoint').glob('*/reference-runtime/nexus'))
for d in rt.iterdir():
 if d.is_dir():sys.path.insert(0,str(d))
from experiments import ExperimentLab
from lab_runtime import snapshot
from federation import fingerprint
def sha(p):return hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
def backend(src,stage,spec):
 m=json.loads(src.read_text())
 for p,h in m['checksums'].items():
  if sha(B/p)!=h:raise ValueError('integrity mismatch: '+p)
 logs={}
 with tempfile.TemporaryDirectory(dir=B) as tmp:
  tmp=Path(tmp)
  def node(name,argv,filename):
   p=subprocess.run(['node',str(B/name),*map(str,argv)],cwd=B,capture_output=True,text=True,timeout=35)
   (stage/(filename+'.log')).write_text(p.stdout+p.stderr)
   return p.returncode
  dht=stage/'dht-proof.json'
  dht_rc=node('native-proof.cjs',[tmp/'dht-state',dht],'dht-proof')
  store=stage/'storage-proof.json'
  storage_rc=node('storage-proof.cjs',[store,tmp/'storage-state'],'storage-proof')
  assert storage_rc==0
  measures=[]
  for i in range(3):
   f=stage/f'tcp-{i+1}.json'
   assert node('tcp-peer-proof.cjs',[tmp/f'tcp-state-{i}',f],f'tcp-{i+1}')==0
   r=json.loads(f.read_text());assert r['pass'] and r['distinct_processes'];measures.append(r['exchange_ms'])
  extra=B/'official-client'/'squashfs-root'
  profile=tmp/'profile';profile.mkdir()
  env=os.environ.copy();env.update({'XDG_CONFIG_HOME':str(profile),'XDG_CACHE_HOME':str(profile),'APPDIR':str(extra)})
  try:
   p=subprocess.run([str(extra/'Keet')],cwd=extra,env=env,text=True,capture_output=True,timeout=15)
   rc=p.returncode; logfile=p.stdout+p.stderr
  except subprocess.TimeoutExpired as ex:
   rc='running_at_timeout';logfile=str(ex.stdout or '')+str(ex.stderr or '')
  (stage/'official-client-boot.log').write_text(logfile)
  for name in ['package.json','package-lock.json','scoped-registry.json','native-proof.cjs','storage-proof.cjs','tcp-peer-proof.cjs','nexus_keethp.py']:
   shutil.copy2(B/name,stage/name)
  shutil.copy2(extra/'resources/app/package.json',stage/'official-package.json')
  shutil.copy2(extra/'resources/app/dep-versions.json',stage/'official-dep-versions.json')
  shutil.copy2(B/'keet-client.sha256',stage/'keet-client.sha256')
  official=json.loads((stage/'official-package.json').read_text());v=json.loads((stage/'official-dep-versions.json').read_text());r=json.loads(dht.read_text())
  data={'promoted':False,'native_identity':True,'storage_and_replication':True,'tcp_two_processes':{'passed':len(measures),'elapsed_ms':measures},'dht':{'exit':dht_rc,'pass':'hyperswarm-peer-discovery-and-encrypted-roundtrip'in r['tests'],'blocker':'EPERM on UDX network-interface watcher' if 'operation not permitted' in r.get('error','') else r.get('error')},'official_client':{'app_version':official['version'],'core':v['@holepunchto/keet-core'],'store':v['@holepunchto/keet-store'],'exit':rc,'socket_permission_denied':'Operation not permitted' in logfile,'room_join_verified':False},'github_runners':0,'official_download_sha256':m['official_download_sha256'],'scope':'Private synthetic local proof. True DHT and official Keet rooms remain unqualified.'}
  return data
if __name__=='__main__':
 native=parent/'native'
 old=ExperimentLab(native,'nexus-integration',{}).verify_job('VW-DRAMA-9b81ddc69b')
 par=old['anchor']; print('Verified existing native Brain and parent experiment',par,flush=True)
 extra=B/'official-client'/'squashfs-root'
 names=['package.json','package-lock.json','native-proof.cjs','storage-proof.cjs','tcp-peer-proof.cjs','nexus_keethp.py','official-client/squashfs-root/Keet','official-client/squashfs-root/resources/app/dep-versions.json']
 m={'checksums':{p:sha(B/p) for p in names},'official_download_sha256':sha(B/'Keet-x64.tar.gz')}
 input=B/'input-manifest.json';input.write_text(json.dumps(m,indent=2))
 lab=ExperimentLab(native,'nexus-integration',{'keet-interoperability-proof':backend});job='KEET-P01-'+uuid.uuid4().hex[:10];spec={'id':job,'backend':'keet-interoperability-proof','input':sha(input),'parents':[par],'domain':'software','ram_bytes':1024**3,'disk_bytes':200*1024**2}
 assert lab.submit(spec);r=lab.run(job,input);v=lab.verify_job(job);assert json.loads(json.dumps(r))==v
 (B/'nexus-receipt.json').write_text(json.dumps(v,indent=2));(B/'artifact-path.txt').write_text(str(lab.store/v['anchor']));print(json.dumps(v,indent=2))
