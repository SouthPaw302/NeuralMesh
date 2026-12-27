from pathlib import Path
import json,sys,shutil,hashlib,uuid
from contextlib import closing
base=Path(__file__).resolve().parent
for d in sorted((base/'native/source/nexus').iterdir()):
 if d.is_dir():sys.path.insert(0,str(d))
from lab_runtime import restore,snapshot,verify_archive,sha_file,check_packet
from lab import Ledger
from experiments import ExperimentLab
m=json.loads((base/'restored/ARCHIVE-MANIFEST.json').read_text())
for n,d in m['files'].items():
 p=base/'restored'/n
 assert p.stat().st_size==d['bytes'] and sha_file(p)==d['sha256'],n
prev=json.loads((base/'restored/evidence/GS20-NEXUS-RECEIPT.json').read_text())
anchor=prev['checkpoint']['anchor'];p=base/'restored/snapshots'/(anchor+'.zip')
assert sha_file(p)==prev['checkpoint']['sha256'];verify_archive(p,anchor)
root=base/'state';brain=restore(p,anchor,root)
shutil.copytree(base/'restored/state/nexus-integration/experiment-artifacts',brain.root/'experiment-artifacts',dirs_exist_ok=True)
lab=ExperimentLab(root,brain.project,{})
prior=lab.verify_job('GS20-ed3600c40490');assert prior['anchor']==prev['native_job']['anchor']
with closing(brain.connect()) as c:
 assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
 for _,r in c.execute('select id,result from jobs_v4 where status="done"'):assert check_packet(json.loads(r))
ledger=Ledger(brain);before=ledger.counts();assert not before.get('queued') and not before.get('running')
jid='RL01-BOOT-'+uuid.uuid4().hex[:12]
assert ledger.submit({'id':jid,'kind':'arithmetic','payload':{'values':[3,7,11]},'description':'Recurrent learning qualification boot'}) and ledger.work(limit=1)==1
with closing(brain.connect()) as c:
 status,r=c.execute('select status,result from jobs_v4 where id=?',(jid,)).fetchone();packet=json.loads(r);assert status=='done' and check_packet(packet) and packet['data']['receipt']['result']['sum']==21
ss=snapshot(root,brain.project,base/'snapshots');verify_archive(ss['path'],ss['anchor'])
out={'source_commit':m['commit'],'parent_checkpoint':anchor,'prior_job':prior['id'],'prior_anchor':prior['anchor'],'native_job':packet,'checkpoint':{k:v for k,v in ss.items() if k!='path'},'ledger_before':before,'ledger_after':ledger.counts(),'runner_dispatches':0}
(base/'RL01-BOOT.json').write_text(json.dumps(out,indent=2)+'\n')
print(jid,ss['anchor'])
