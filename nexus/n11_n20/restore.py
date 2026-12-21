"""Read-only identity checks and model/knowledge reproduction in a new process."""
import argparse,json,hashlib,sqlite3
from pathlib import Path
from engine import NeuralRouter, make_rows, TEST, LABELS, route_score, Memory, checked
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def restore(path,anchor):
    p=Path(path);m=p/'manifest.json'
    if sha(m)!=anchor:raise ValueError('manifest anchor mismatch')
    manifest=json.loads(m.read_text())
    allowed={'phase1.npz','neural-router.npz','memory.sqlite','legacy-router.json','numeric-specialists.json','experience.json'}
    if manifest.get('schema')!=1 or set(manifest['files'])!=allowed:raise ValueError('bad manifest')
    for name,h in manifest['files'].items():
        if sha(p/name)!=h:raise ValueError('checkpoint file mismatch: '+name)
    router=NeuralRouter.load(p/'neural-router.npz')
    rows=make_rows(TEST,'test',100)
    e=json.loads((p/'experience.json').read_text())
    assert all(checked(r,e['receipts'][r['id']]) for r in e['train'])
    assert router.trained=={r['id'] for r in e['train']}
    mem=Memory(p/'memory.sqlite')
    result={'heldout_total':len(rows),'correct':route_score(router,rows),'predictions':[router.predict(x['description']) for x in rows],'training_examples':len(router.trained),'scopes':{s:len(mem.rows(s)) for s in ('nexus','n09_2','n11_n20','n11_n20_summary')}}
    with sqlite3.connect(p/'memory.sqlite') as c:assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    for name,h in manifest['files'].items():assert sha(p/name)==h
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('checkpoint');p.add_argument('--anchor',required=True);a=p.parse_args()
    print(json.dumps(restore(a.checkpoint,a.anchor),indent=2))
