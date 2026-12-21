"""NEXUS/2: bounded project-local verified computation and exchange.
Trusted host configures project, roles and explicit source grants."""
import argparse,json,hashlib,sqlite3,sys,os,re,time,subprocess,math
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'n11_n20'))
from engine import NeuralRouter,checked,receipt_for,LABELS
from runtime import canonical,fingerprint,validate
MAX_BYTES=8_000_000
ANCHOR='f498df8272978298d7cf15c108d93b071169d04edcb691401e8c5933f130c2c6'
def name(s):
    if not isinstance(s,str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,62}',s):raise ValueError('invalid project')
    return s
def row_validate(row):
    if set(row)!= {'id','kind','payload','description'} or row['kind'] not in LABELS or not isinstance(row['description'],str) or not 1<=len(row['description'])<=2000:raise ValueError('invalid row')
    validate([{k:row[k] for k in ('id','kind','payload')}],1)
def verified(row,r):
    row_validate(row)
    try:return checked(row,r)
    except (ValueError,TypeError,KeyError,ZeroDivisionError,OverflowError):return False
def packet(project,row,receipt):
    name(project)
    if not verified(row,receipt):raise ValueError('unverified receipt')
    # Stable identity excludes host-specific timing and PID.
    stable={k:receipt[k] for k in ('id','kind','status','input_sha256','result_sha256','result')}
    data={'source':project,'row':row,'receipt':stable}
    return {'data':data,'sha256':fingerprint(data)}
def check_packet(p):
    if set(p)!= {'data','sha256'} or fingerprint(p['data'])!=p['sha256']:raise ValueError('packet digest mismatch')
    d=p['data']
    if set(d)!= {'source','row','receipt'}:raise ValueError('packet schema')
    return packet(d['source'],d['row'],d['receipt'])==p
class Brain:
    def __init__(self,root,project,router=None,*,allowed_sources=()):
        self.project=name(project);self.allowed=frozenset(name(x) for x in allowed_sources)
        self.root=Path(root)/self.project;self.root.mkdir(parents=True,exist_ok=True)
        self.db=self.root/'brain.sqlite';self.router=router
        with closing(self.connect()) as c:
            c.execute('CREATE TABLE IF NOT EXISTS experiences (sha TEXT PRIMARY KEY, source TEXT NOT NULL, task TEXT NOT NULL, packet TEXT NOT NULL, UNIQUE(source,task))');c.commit()
    def connect(self):return sqlite3.connect(self.db,timeout=10)
    def _insert(self,packets):
        if len(packets)>1000 or len(canonical(packets))>MAX_BYTES:raise ValueError('bounded exchange')
        with closing(self.connect()) as c, c:
            c.execute('BEGIN IMMEDIATE');n=0
            for p in packets:
                if not check_packet(p):raise ValueError('invalid experience')
                d=p['data'];s=d['source'];i=d['row']['id']
                if s!=self.project and s not in self.allowed:raise PermissionError('source not authorized')
                existing=c.execute('SELECT sha FROM experiences WHERE source=? AND task=?',(s,i)).fetchone()
                if existing and existing[0]!=p['sha256']:raise ValueError('conflicting task identity')
                n+=c.execute('INSERT OR IGNORE INTO experiences VALUES(?,?,?,?)',(p['sha256'],s,i,canonical(p).decode())).rowcount
            return n
    def execute(self,row,*,role='chat',backend='local'):
        if role not in ('chat','specialist','swarm'):raise ValueError('unknown role')
        row_validate(row)
        if backend=='local':r=receipt_for(row)
        elif backend=='process':
            proc=subprocess.run([sys.executable,str(Path(__file__).resolve()),'worker'],input=canonical(row),capture_output=True,timeout=30,check=True)
            r=json.loads(proc.stdout)
        else:raise ValueError('unavailable backend; no implicit remote fallback')
        p=packet(self.project,row,r);self._insert([p]);return p
    def route(self,description):
        return self.router.predict(description) if self.router else None
    def collaborate(self,row):
        # Router and learned affine specialist propose; the exact worker independently verifies.
        row_validate(row)
        chosen=self.route(row['description'])
        if chosen!=row['kind']:return {'status':'abstained','selected':chosen}
        k=row['kind'];payload=row['payload'];proposal=None
        if k=='arithmetic' and len(payload.get('values',[]))==3:
            m=self.numeric['sum'];proposal=sum(w*v/100 for w,v in zip(m['weights'],payload['values']))*100+m['bias']*100
            field='sum'
        elif k=='temperature':
            m=self.numeric['fahrenheit'];proposal=(m['weights'][0]*payload['celsius']/100+m['bias'])*100;field='fahrenheit'
        p=self.execute(row,role='specialist')
        agrees=None if proposal is None else math.isclose(proposal,p['data']['receipt']['result'][field],rel_tol=1e-9,abs_tol=1e-8)
        return {'status':'verified','selected':chosen,'proposal':proposal,'proposal_agrees':agrees,'packet':p}
    def rows(self):
        with closing(self.connect()) as c:
            rows=[json.loads(x[0]) for x in c.execute('SELECT packet FROM experiences ORDER BY sha')]
        if not all(check_packet(x) for x in rows):raise ValueError('stored packet invalid')
        return rows
    def export(self,*,own_only=True):
        rows=[p for p in self.rows() if not own_only or p['data']['source']==self.project]
        data={'schema':'NEXUS/2','project':self.project,'packets':rows}
        return {'data':data,'sha256':fingerprint(data)}
    def ingest(self,bundle,*,expected_sha):
        if set(bundle)!= {'data','sha256'} or bundle['sha256']!=expected_sha or fingerprint(bundle['data'])!=expected_sha:raise ValueError('bundle digest mismatch')
        d=bundle['data']
        if set(d)!= {'schema','project','packets'} or d['schema']!='NEXUS/2' or not isinstance(d['packets'],list):raise ValueError('bundle schema')
        source=name(d['project'])
        if source!=self.project and source not in self.allowed:raise PermissionError('bundle origin not authorized')
        if any(p['data']['source']!=source for p in d['packets']):raise ValueError('transitive exchange prohibited')
        return self._insert(d['packets'])
    def learn(self):
        # Project-owned verified experience only; no retraining from imported descriptions.
        if self.router is None:raise ValueError('router not initialized')
        # replay actual checkpoint training dataset supplied by host in initialize below
        old=self.replay
        owned=[p['data']['row'] for p in self.rows() if p['data']['source']==self.project]
        fresh=[dict(r,id=self.project+':'+r['id']) for r in owned]
        new=[r for r in fresh if r['id'] not in self.router.trained]
        if new:self.router.fit(old+fresh,epochs=40)
        return len(new)
    def save_router(self,path):
        if self.router is None:raise ValueError('no router')
        self.router.save(path)
def initialize(root,project,checkpoint,allowed_sources=()):
    from restore import restore
    restore(checkpoint,ANCHOR)
    b=Brain(root,project,NeuralRouter.load(Path(checkpoint)/'neural-router.npz'),allowed_sources=allowed_sources)
    b.replay=json.loads((Path(checkpoint)/'experience.json').read_text())['train']
    b.numeric=json.loads((Path(checkpoint)/'numeric-specialists.json').read_text())
    return b
def main():
    ap=argparse.ArgumentParser();ap.add_argument('operation',choices=['worker','execute','export','ingest']);ap.add_argument('--root');ap.add_argument('--project');ap.add_argument('--role',default='chat');ap.add_argument('--backend',default='local');ap.add_argument('--source',action='append',default=[]);ap.add_argument('--anchor');a=ap.parse_args()
    if a.operation=='worker':
        row=json.loads(sys.stdin.buffer.read(MAX_BYTES+1));row_validate(row);out=receipt_for(row)
    else:
        b=Brain(a.root,a.project,allowed_sources=a.source)
        if a.operation=='execute':out=b.execute(json.loads(sys.stdin.buffer.read(MAX_BYTES+1)),role=a.role,backend=a.backend)
        elif a.operation=='export':out=b.export()
        else:out={'inserted':b.ingest(json.loads(sys.stdin.buffer.read(MAX_BYTES+1)),expected_sha=a.anchor)}
    print(json.dumps(out,allow_nan=False))
if __name__=='__main__':main()
