from pathlib import Path
import json,sys,hashlib,statistics
from contextlib import closing
base=Path(__file__).resolve().parent
for d in sorted((base/'native/source/nexus').iterdir()):
 if d.is_dir():sys.path.insert(0,str(d))
from lab_runtime import snapshot,verify_archive,sha_file
from experiments import ExperimentLab
lab=ExperimentLab(base/'state','nexus-integration',{})
jobs={}
for name in ['trm','plastic','attractor']:
 p=base/name
 r=json.loads((p/'NEXUS-RECEIPT.json').read_text())
 assert r==lab.verify_job(r['id'])
 assert r['result']['completed'] and r['result']['exit_code']==0
 s=json.loads((p/'native-input.json').read_text())
 for n,h in s['input_sha256'].items():assert sha_file(p/n)==h
 for n in s['required']:assert sha_file(p/n)==sha_file(lab.store/r['anchor']/Path(n).name)
 jobs[name]={'id':r['id'],'anchor':r['anchor'],'seconds':r['result']['seconds'],'output_files':len(r['result']['outputs'])}
assert len(json.loads((base/'trm/results.json').read_text())['runs'])==6
assert len(list((base/'plastic/results').glob('*.json')))==8
assert len(json.loads((base/'attractor/results.json').read_text())['results'])==9
assert json.loads((base/'trm/AUDIT.json').read_text())['evidence_validated']
assert json.loads((base/'plastic/audit.json').read_text())['result_count']==8
with closing(lab.brain.connect()) as c: assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
ss=snapshot(base/'state','nexus-integration',base/'snapshots');verify_archive(ss['path'],ss['anchor'])
out={'jobs':jobs,'runs':23,'native_boot':json.loads((base/'RL01-BOOT.json').read_text())['native_job']['data']['receipt']['id'],'checkpoint':{k:v for k,v in ss.items() if k!='path'},'engineering':'PASS','scientific':'NO_ADVANTAGE_ESTABLISHED','no_promotion':True,'actions_used':0}
(base/'RL-FINAL-AUDIT.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out))
