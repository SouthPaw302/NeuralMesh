from pathlib import Path
from contextlib import closing
import json, uuid, time, shutil, sys
from lab_runtime import restore,snapshot,sha_file,check_packet,verify_archive
from lab import Ledger,consolidate
from catalog import Catalog
from experiments import verify
p=Path('restore/native'); r=json.loads((p/'boot-output/BOOT_RECEIPT.json').read_text()); root=Path('runtime'); root.mkdir(exist_ok=True)
for name,h in json.loads((p/'manifest.json').read_text()).items(): assert sha_file(p/name)==h
for directory in ('a','b'):
 d=Path('restore/extra')/directory
 for n,h in json.loads((d/'manifest.json').read_text())['files'].items(): assert sha_file(d/n)==h
s=r['boot_reports'][0]['snapshot']; f=p/'boot-output/snapshots'/(s['anchor']+'.zip'); assert sha_file(f)==s['sha256']; b=restore(f,s['anchor'],root)
a=Path('restore/extra/a'); ar=json.loads((a/'proof145/report.json').read_text())['native_receipt']; src=a/'state/nexus-integration/experiment-artifacts'/ar['anchor']; verify(src,ar['anchor']); cat=Catalog(root,b.project); shutil.copytree(src,cat.lab.store/ar['anchor']); assert cat.lab.verify_job(ar['id'])==ar
v=r['vault']['snapshot']; vf=p/'boot-output/snapshots'/(v['anchor']+'.zip'); assert sha_file(vf)==v['sha256']; vb=restore(vf,v['anchor'],root); vc=Catalog(root,vb.project); z=Path('restore/extra/b/i145-remote'); transfer=json.loads((z/'vault-proof.json').read_text())['transfer']; vc.receive(z/'vault-transfer.zip',expected_sha=transfer['sha256'],authenticated_source='nexus-native-runner'); model=vc.verify_model(transfer['anchor'])
ledger=Ledger(b); before=ledger.counts(); assert not before.get('queued') and not before.get('running'); row={'id':'BOOTNS'+uuid.uuid4().hex[:10],'kind':'arithmetic','payload':{'values':[12,29,2026]},'description':'NeuralSplice native boot check'}; assert ledger.submit(row) and ledger.work(limit=1)==1
with closing(b.connect()) as c:
 assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; status,raw=c.execute('select status,result from jobs_v4 where id=?',(row['id'],)).fetchone()
packet=json.loads(raw); assert status=='done' and check_packet(packet) and packet['data']['receipt']['result']['sum']==2067
sn=snapshot(root,b.project,Path('results/snapshots')); verify_archive(sn['path'],sn['anchor']); out={'source':'d002670d82157125dcc1e21b746ee3f4840be55a','prior_snapshot':s['anchor'],'ledger_before':before,'ledger_after':ledger.counts(),'receipt':packet,'snapshot':sn,'model_verified':model['anchor'],'runner_dispatches':0,'pulse_scope':'local native receipt; no remote federation'}; Path('results/boot.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
