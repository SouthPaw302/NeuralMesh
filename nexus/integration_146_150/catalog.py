"""Project-bound persistent model catalog and explicit Nexus artifact handoff.
Reuses native Brain DB, experiment receipts, Pulse lineage and snapshot primitives.
Host-authenticated exchange channel required; hashes establish integrity, not identity.
"""
import json,sys,os,tempfile,zipfile,shutil,stat
from pathlib import Path,PurePosixPath
from contextlib import closing
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integration_141_145'))
from experiments import ExperimentLab,verify,manifest,SCHEMA,digest,MAX_TOTAL,MAX_FILE,canonical,fingerprint,sha_file
from lab_runtime import name
from pulse import create,feedback
MAX_ZIP=MAX_TOTAL+1024**2
class Catalog:
    def __init__(self,root,project):
        self.lab=ExperimentLab(root,project,{})
        self.project=self.lab.project
        self.store=self.lab.brain.root/'catalog-artifacts';self.store.mkdir(exist_ok=True)
        with self.lab.tx() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS model_catalog_v1(anchor TEXT PRIMARY KEY,source TEXT NOT NULL,record TEXT NOT NULL)''')
            c.execute('''CREATE TABLE IF NOT EXISTS model_exchange_v1(target TEXT PRIMARY KEY)''')
            c.execute('''CREATE TABLE IF NOT EXISTS model_feedback_v1(anchor TEXT PRIMARY KEY,record TEXT NOT NULL)''')
    def list(self):
        with closing(self.lab.brain.connect()) as c:return [json.loads(x[0]) for x in c.execute('SELECT record FROM model_catalog_v1 ORDER BY anchor')]
    def get(self,a):
        if not digest(a):raise ValueError('anchor')
        with closing(self.lab.brain.connect()) as c:r=c.execute('SELECT record FROM model_catalog_v1 WHERE anchor=?',(a,)).fetchone()
        if not r:raise KeyError(a)
        return json.loads(r[0])
    def _insert(self,r):
        a=r['anchor'];raw=canonical(r).decode()
        with self.lab.tx() as c:
            old=c.execute('SELECT record FROM model_catalog_v1 WHERE anchor=?',(a,)).fetchone()
            if old and old[0]!=raw:raise ValueError('catalog identity conflict')
            return bool(c.execute('INSERT OR IGNORE INTO model_catalog_v1 VALUES(?,?,?)',(a,r['source'],raw)).rowcount)
    def register(self,job):
        receipt=self.lab.verify_job(job);a=receipt['anchor'];m=verify(self.lab.store/a,a)
        files=m['files'];weights=[n for n in files if n.endswith(('.npz','.safetensors','.gguf'))]
        if not weights:raise ValueError('no model artifact')
        r={'anchor':a,'source':self.project,'job':job,'manifest':m,'receipt':receipt,'weights':sorted(weights),'activation':'review-only'}
        self._insert(r);return r
    def allow_export(self,target):
        name(target)
        if target==self.project:raise ValueError('same project')
        with self.lab.tx() as c:c.execute('INSERT OR IGNORE INTO model_exchange_v1 VALUES(?)',(target,))
    def revoke_export(self,target):
        name(target)
        with self.lab.tx() as c:c.execute('DELETE FROM model_exchange_v1 WHERE target=?',(target,))
    def export(self,anchor,target,path):
        name(target);r=self.get(anchor)
        if r['source']!=self.project:raise PermissionError('no transitive export')
        with closing(self.lab.brain.connect()) as c:
            if not c.execute('SELECT 1 FROM model_exchange_v1 WHERE target=?',(target,)).fetchone():raise PermissionError('outbound target denied')
        src=self.lab.store/anchor;verify(src,anchor)
        envelope={'schema':'NEXUS/MODEL-EXCHANGE/1','source':self.project,'target':target,'record':r}
        path=Path(path)
        with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('envelope.json',canonical(envelope))
            for n in sorted(set(r['manifest']['files'])|{'manifest.json'}):z.write(src/n,'artifact/'+n)
        return {'path':str(path),'sha256':sha_file(path),'anchor':anchor,'target':target}
    def receive(self,path,*,expected_sha,authenticated_source):
        # Transport/host supplies authenticated source; caller cannot derive it from the archive.
        name(authenticated_source)
        if authenticated_source not in self.lab.brain.allowed:raise PermissionError('incoming source denied')
        p=Path(path)
        if not digest(expected_sha) or p.stat().st_size>MAX_ZIP or sha_file(p)!=expected_sha:raise ValueError('archive digest')
        with zipfile.ZipFile(p) as z:
            infos=z.infolist();names=[i.filename for i in infos]
            if len(infos)>66 or len(names)!=len(set(names)) or sum(i.file_size for i in infos)>MAX_ZIP or any(i.file_size>MAX_FILE or stat.S_ISLNK(i.external_attr>>16) for i in infos):raise ValueError('archive bounds')
            if 'envelope.json' not in names or z.getinfo('envelope.json').file_size>200000:raise ValueError('envelope missing/oversize')
            e=json.loads(z.read('envelope.json'))
            if set(e)!={'schema','source','target','record'} or e['schema']!='NEXUS/MODEL-EXCHANGE/1' or e['source']!=authenticated_source or e['target']!=self.project:raise PermissionError('exchange binding')
            r=e['record'];a=r['anchor'];m=r['manifest'];receipt=r['receipt']
            if set(r)!={'anchor','source','job','manifest','receipt','weights','activation'} or r['source']!=authenticated_source or r['activation']!='review-only' or not digest(a) or fingerprint(m)!=a or m['project']!=authenticated_source or m['schema']!=SCHEMA:raise ValueError('record binding')
            if receipt['anchor']!=a or receipt['project']!=authenticated_source or receipt['id']!=r['job'] or receipt['promoted'] is not False or m['spec']['id']!=r['job']:raise ValueError('receipt binding')
            lineage=create(m['spec']['domain'],a,m['spec']['parents'],operator='nexus-host')
            if lineage!=receipt['lineage']:raise ValueError('lineage mismatch')
            weights=sorted(n for n in m['files'] if n.endswith(('.npz','.safetensors','.gguf')))
            if not weights or weights!=r['weights']:raise ValueError('weight references')
            expected=set(m['files'])|{'manifest.json'}
            if set(names)!={'envelope.json'}|{'artifact/'+n for n in expected}:raise ValueError('archive members')
            for n in expected:
                posix=PurePosixPath(n)
                if posix.is_absolute() or '..' in posix.parts or '\\' in n or not posix.parts:raise ValueError('artifact path')
            with tempfile.TemporaryDirectory(dir=self.store) as td:
                stage=Path(td)/'artifact';stage.mkdir()
                for n in expected:
                    out=stage/n;out.parent.mkdir(parents=True,exist_ok=True)
                    with z.open('artifact/'+n) as src,out.open('xb') as dst:shutil.copyfileobj(src,dst)
                if verify(stage,a)!=m or json.loads((stage/'result.json').read_bytes())!=receipt['result']:raise ValueError('result integrity')
                target=self.store/a
                if not target.exists():stage.rename(target)
                verify(target,a)
        return {'inserted':self._insert(r),'anchor':a,'activation':'review-only'}
    def verify_model(self,a):
        r=self.get(a);store=self.lab.store if r['source']==self.project else self.store
        if verify(store/a,a)!=r['manifest']:raise ValueError('manifest mismatch')
        return r
    def add_feedback(self,a,criterion,observation,evidence_sha):
        r=self.verify_model(a);node=r['receipt']['lineage']
        f=feedback(node,criterion,observation,evidence_sha)
        # Existing Pulse deliberately labels feedback unverified. Never promote.
        raw=canonical(f).decode()
        with self.lab.tx() as c:c.execute('INSERT OR IGNORE INTO model_feedback_v1 VALUES(?,?)',(f['sha256'],raw))
        return f
