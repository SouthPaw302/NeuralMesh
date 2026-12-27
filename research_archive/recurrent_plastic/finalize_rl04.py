from pathlib import Path
import json,sys
from contextlib import closing
base=Path(__file__).resolve().parent
for d in sorted((base/'native/source/nexus').iterdir()):
 if d.is_dir():sys.path.insert(0,str(d))
from lab_runtime import snapshot,verify_archive,sha_file
from experiments import ExperimentLab
lab=ExperimentLab(base/'state-rl04','nexus-integration',{})
jobs={}
for name,count in [('rl04',12),('rl05',24),('rl06',18)]:
 p=base/name
 r=json.loads((p/'NEXUS-RECEIPT.json').read_text())
 assert r==lab.verify_job(r['id'])
 assert r['result']['completed'] and r['result']['exit_code']==0
 s=json.loads((p/'native-input.json').read_text())
 for n,h in s['input_sha256'].items():assert sha_file(p/n)==h
 for n in s['required']:assert sha_file(p/n)==sha_file(lab.store/r['anchor']/Path(n).name)
 assert sum(n.endswith('.pt') for n in s['required'])==count
 jobs[name]={'id':r['id'],'anchor':r['anchor'],'seconds':r['result']['seconds'],'checkpoints':count}
assert len(json.loads((base/'rl04/results.json').read_text())['runs'])==12
assert len(list((base/'rl05/results').glob('*.json')))==24
assert len(json.loads((base/'rl06/results.json').read_text())['training'])==18
with closing(lab.brain.connect()) as c: assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
ss=snapshot(base/'state-rl04','nexus-integration',base/'snapshots-rl04');verify_archive(ss['path'],ss['anchor'])
out={'jobs':jobs,'training_trajectories':18,'checkpoints':54,'native_boot':json.loads((base/'RL04-BOOT.json').read_text())['native_job']['data']['receipt']['id'],'checkpoint':{k:v for k,v in ss.items() if k!='path'},'engineering':'PASS','no_promotion':True,'actions_used':0}
(base/'RL04-FINAL-AUDIT.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
