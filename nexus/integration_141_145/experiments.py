"""Nexus experiment lifecycle extension. Existing project Brain owns the job ledger.
Trusted host explicitly configures registered backend handlers and input files.
No prompt-selected commands, unattended dispatch, automatic promotion or implicit downloads.
"""
import hashlib,json,os,re,sqlite3,sys,tempfile,time,uuid,shutil
from pathlib import Path
from contextlib import closing,contextmanager
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'n36_n45'))
from lab import open_project,caps,canonical,fingerprint,sha_file
from pulse import create as pulse_create
SCHEMA='NEXUS/EXPERIMENT/1'
MAX_FILE=8*1024**3
MAX_TOTAL=16*1024**3
def digest(v):return isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v) is not None
def identity(v):return isinstance(v,str) and re.fullmatch('[a-zA-Z0-9_-]{1,64}',v) is not None
def check_spec(spec):
    if set(spec)!={'id','backend','input','parents','domain','ram_bytes','disk_bytes'}:raise ValueError('spec fields')
    if not identity(spec['id']) or not identity(spec['backend']) or not digest(spec['input']):raise ValueError('spec identity')
    if not isinstance(spec['parents'],list) or len(spec['parents'])>8 or len(set(spec['parents']))!=len(spec['parents']) or not all(digest(v) for v in spec['parents']):raise ValueError('parent digests')
    if spec['domain'] not in ('music','media','software','math','science'):raise ValueError('domain')
    if any(type(spec[k]) is not int or not 0<=spec[k]<=MAX_TOTAL for k in ('ram_bytes','disk_bytes')):raise ValueError('resource request')
def manifest(directory):
    d=Path(directory);files={};total=0
    for p in sorted(d.rglob('*')):
        if p.is_symlink():raise ValueError('symlink artifact')
        if not p.is_file():continue
        n=p.relative_to(d).as_posix()
        if n=='manifest.json':continue
        if p.stat().st_size>MAX_FILE:raise ValueError('file bound')
        total+=p.stat().st_size
        if total>MAX_TOTAL or len(files)>=64:raise ValueError('artifact bound')
        files[n]={'bytes':p.stat().st_size,'sha256':sha_file(p)}
    if not files:raise ValueError('empty artifact')
    return files
def verify(directory,anchor):
    d=Path(directory);p=d/'manifest.json'
    if p.is_symlink() or p.stat().st_size>100000:raise ValueError('manifest bound')
    m=json.loads(p.read_bytes())
    if fingerprint(m)!=anchor or m['files']!=manifest(d):raise ValueError('artifact integrity')
    return m
class ExperimentLab:
    def __init__(self,root,project,backends):
        self.brain=open_project(root,project);self.project=project
        self.store=self.brain.root/'experiment-artifacts';self.store.mkdir(exist_ok=True)
        self.backends=dict(backends)
        with self.tx() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS experiments_v5(id TEXT PRIMARY KEY,spec TEXT NOT NULL,state TEXT NOT NULL,lease TEXT,started REAL,receipt TEXT)''')
    @contextmanager
    def tx(self):
        with closing(self.brain.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE');yield c
    def submit(self,spec):
        check_spec(spec)
        if spec['backend'] not in self.backends:raise ValueError('unregistered backend')
        raw=canonical(spec).decode()
        with self.tx() as c:
            old=c.execute('SELECT spec FROM experiments_v5 WHERE id=?',(spec['id'],)).fetchone()
            if old and old[0]!=raw:raise ValueError('job id conflict')
            return bool(c.execute("INSERT OR IGNORE INTO experiments_v5(id,spec,state) VALUES(?,?,'queued')",(spec['id'],raw)).rowcount)
    def status(self,job):
        with closing(self.brain.connect()) as c:
            r=c.execute('SELECT spec,state,receipt FROM experiments_v5 WHERE id=?',(job,)).fetchone()
        if r is None:raise KeyError(job)
        return {'spec':json.loads(r[0]),'state':r[1],'receipt':json.loads(r[2]) if r[2] else None}
    def preflight(self,job,input_path):
        r=self.status(job);s=r['spec'];p=Path(input_path)
        if r['state']!='queued':raise ValueError('job not queued')
        if not p.is_file() or p.is_symlink() or p.stat().st_size>MAX_FILE or sha_file(p)!=s['input']:raise ValueError('input integrity')
        resources=caps(self.brain.root)
        if (resources['ram_available'] or 0)<s['ram_bytes'] or resources['disk_available']<s['disk_bytes']:
            return {'admitted':False,'reason':'local capacity','resources':resources}
        return {'admitted':True,'resources':resources}
    def run(self,job,input_path):
        admission=self.preflight(job,input_path)
        if not admission['admitted']:return admission
        s=self.status(job)['spec'];token=uuid.uuid4().hex;t=time.monotonic()
        with self.tx() as c:
            if c.execute("UPDATE experiments_v5 SET state='running',lease=?,started=? WHERE id=? AND state='queued'",(token,time.time(),job)).rowcount!=1:raise ValueError('already claimed')
        try:
            with tempfile.TemporaryDirectory(dir=self.store) as tmp:
                stage=Path(tmp)/'artifact';stage.mkdir()
                # Copy the admitted bytes to job-owned staging before execution.
                source=Path(tmp)/'input';shutil.copyfile(input_path,source)
                if sha_file(source)!=s['input']:raise ValueError('input changed')
                result=self.backends[s['backend']](source,stage,s)
                if not isinstance(result,dict) or result.get('promoted') is not False:raise ValueError('backend result contract')
                (stage/'result.json').write_bytes(canonical(result))
                m={'schema':SCHEMA,'project':self.project,'spec':s,'files':manifest(stage)}
                anchor=fingerprint(m);(stage/'manifest.json').write_bytes(canonical(m))
                target=self.store/anchor
                if not target.exists():stage.rename(target)
                verify(target,anchor)
                lineage=pulse_create(s['domain'],anchor,s['parents'],operator='nexus-host')
                rec={'schema':SCHEMA,'project':self.project,'id':job,'backend':s['backend'],'anchor':anchor,'result':result,'lineage':lineage,'elapsed_seconds':time.monotonic()-t,'promoted':False}
                with self.tx() as c:
                    if c.execute("UPDATE experiments_v5 SET state='done',lease=NULL,receipt=? WHERE id=? AND state='running' AND lease=?",(canonical(rec).decode(),job,token)).rowcount!=1:raise ValueError('lease lost')
                return rec
        except BaseException as e:
            with self.tx() as c:
                c.execute("UPDATE experiments_v5 SET state='failed',lease=NULL,receipt=? WHERE id=? AND lease=?",(canonical({'error':type(e).__name__,'promoted':False}).decode(),job,token))
            raise
    def recover_interrupted(self,job,*,confirm_stopped=False):
        # Operator must first establish the previous process is not alive.
        if confirm_stopped is not True:raise ValueError('operator confirmation required')
        with self.tx() as c:
            return bool(c.execute("UPDATE experiments_v5 SET state='failed',lease=NULL,receipt=? WHERE id=? AND state='running'",(canonical({'error':'interrupted','promoted':False}).decode(),job)).rowcount)
    def verify_job(self,job):
        r=self.status(job)
        if r['state']!='done':raise ValueError('not completed')
        rec=r['receipt'];m=verify(self.store/rec['anchor'],rec['anchor'])
        if m['project']!=self.project or m['spec']!=r['spec'] or rec['id']!=job or rec['backend']!=r['spec']['backend']:raise ValueError('job binding')
        if json.loads((self.store/rec['anchor']/'result.json').read_bytes())!=rec['result']:raise ValueError('result binding')
        return rec
