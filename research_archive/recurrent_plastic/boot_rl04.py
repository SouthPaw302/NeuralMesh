from pathlib import Path
import json,sys,shutil,hashlib,uuid,zipfile
from contextlib import closing
base=Path(__file__).resolve().parent
for d in sorted((base/'native/source/nexus').iterdir()):
 if d.is_dir():sys.path.insert(0,str(d))
from lab_runtime import restore,snapshot,verify_archive,sha_file,check_packet
from lab import Ledger
from experiments import ExperimentLab
archive=base/'RL01-RL03-RECURRENT-PLASTIC-VERIFIED.zip'
assert sha_file(archive)=='9701194215aa684dc6fafda7f8804a65d69fab7bb8d54d9d24e667e18cda238b'
with zipfile.ZipFile(archive) as z:
 m=json.loads(z.read('ARCHIVE-MANIFEST.json'))
 for n,d in m['files'].items():
  b=z.read(n);assert len(b)==d['bytes'] and hashlib.sha256(b).hexdigest()==d['sha256']
 assert m['commit']=='6fc9b6b5bbab42adb650fc5527bd7c9f356fe33d'
 prev=json.loads(z.read('RL-FINAL-AUDIT.json'))
 anchor=prev['checkpoint']['anchor'];p=base/'snapshots'/(anchor+'.zip')
 assert sha_file(p)==prev['checkpoint']['sha256'];verify_archive(p,anchor)
 root=base/'state-rl04';brain=restore(p,anchor,root)
 # Restore the exact immutable artifact files from verified archive.
 prefix='state/nexus-integration/experiment-artifacts/'
 for n in m['files']:
  if n.startswith(prefix):
   t=brain.root/'experiment-artifacts'/n[len(prefix):];t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(z.read(n))
lab=ExperimentLab(root,brain.project,{})
for name,r in prev['jobs'].items():
 prior=lab.verify_job(r['id']);assert prior['anchor']==r['anchor']
with closing(brain.connect()) as c:
 assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
 for _,r in c.execute('select id,result from jobs_v4 where status="done"'):assert check_packet(json.loads(r))
ledger=Ledger(brain);before=ledger.counts();assert not before.get('queued') and not before.get('running')
jid='RL04-BOOT-'+uuid.uuid4().hex[:12]
assert ledger.submit({'id':jid,'kind':'arithmetic','payload':{'values':[4,5,6]},'description':'Recurrent learnability follow-up boot'}) and ledger.work(limit=1)==1
with closing(brain.connect()) as c:
 status,r=c.execute('select status,result from jobs_v4 where id=?',(jid,)).fetchone();packet=json.loads(r);assert status=='done' and check_packet(packet) and packet['data']['receipt']['result']['sum']==15
ss=snapshot(root,brain.project,base/'snapshots-rl04');verify_archive(ss['path'],ss['anchor'])
out={'source_commit':m['commit'],'parent_checkpoint':anchor,'prior_jobs':prev['jobs'],'native_job':packet,'checkpoint':{k:v for k,v in ss.items() if k!='path'},'ledger_before':before,'ledger_after':ledger.counts(),'runner_dispatches':0}
(base/'RL04-BOOT.json').write_text(json.dumps(out,indent=2)+'\n')
print(jid,ss['anchor'])
