"""Host-operated bounded Pulse journal. No public listener or model activation."""
import copy, hashlib, json, sqlite3, struct, sys, wave
from contextlib import closing
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'n36_n45'),str(HERE.parent/'integration_01_10')]
from pulse import create, DOMAINS
from lab import canonical, fingerprint, Ledger
from nexus import repo_id, project_id, inspect
from lab_runtime import open_project

LIMIT=128
GENESIS='0'*64
def need(v,msg):
    if not v:raise ValueError(msg)
def strict(v,keys):need(isinstance(v,dict) and set(v)==set(keys),'schema')
def digest(v):return isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v)
def integer(v,lo,hi):return type(v) is int and lo<=v<=hi
def check_policy(p):
    strict(p,['projects','exchange','panel'])
    need(isinstance(p['projects'],list) and 1<=len(p['projects'])<=16 and len(set(p['projects']))==len(p['projects']),'projects')
    need(all(repo_id(r)==r for r in p['projects']),'canonical repo')
    need(isinstance(p['exchange'],list) and len(p['exchange'])<=128,'exchange')
    for e in p['exchange']:need(isinstance(e,list) and len(e)==2 and e[0]!=e[1] and all(x in p['projects'] for x in e),'grant')
    need(isinstance(p['panel'],list) and 2<=len(p['panel'])<=8 and len(set(p['panel']))==len(p['panel']) and set(p['panel'])<=set(p['projects']),'panel')
def artifact(a,domain):
    strict(a,['type','data'])
    if a['type']=='vector':
        need(domain!='software' and isinstance(a['data'],list) and 1<=len(a['data'])<=8192 and all(integer(x,-32768,32767) for x in a['data']),'vector')
    elif a['type']=='text':
        need(domain!='music' and isinstance(a['data'],str) and 1<=len(a['data'].encode())<=8192,'text')
    else:raise ValueError('artifact type')
    return a
def transform(parent,op):
    strict(op,['name','value'])
    typ=parent[0]['type'];need(all(a['type']==typ for a in parent),'type mismatch')
    a=parent[0]['data'];v=op['value'];n=op['name']
    if n=='gain':
        need(typ=='vector' and len(parent)==1 and integer(v,0,200),'gain')
        out=[max(-32768,min(32767,x*v//100)) for x in a]
    elif n=='reverse':
        need(len(parent)==1 and v is None,'reverse');out=a[::-1]
    elif n=='blend':
        need(typ=='vector' and len(parent)==2 and integer(v,0,100) and len(a)==len(parent[1]['data']),'blend')
        out=[(x*v+y*(100-v))//100 for x,y in zip(a,parent[1]['data'])]
    elif n=='append':
        need(typ=='text' and len(parent)==1 and isinstance(v,str),'append');out=a+v
    else:raise ValueError('unsupported transform')
    return {'type':typ,'data':out}
def visible(n,r):return r==n['owner'] or r in n['audience']
def allowed(p,a,b):return a==b or [a,b] in p['exchange']
def metric(a):
    if a['type']=='vector':
        return {'samples':len(a['data']),'peak':max(map(abs,a['data'])),'sum_squares':sum(x*x for x in a['data'])}
    return {'bytes':len(a['data'].encode())}
def node(p,s,r,b):
    strict(b,['domain','parents','audience','artifact','op'])
    domain=b['domain'];need(domain in DOMAINS,'domain')
    parents=b['parents'];aud=b['audience']
    need(isinstance(parents,list) and len(parents)<=2 and len(set(parents))==len(parents) and all(digest(x) for x in parents),'parents')
    need(isinstance(aud,list) and len(set(aud))==len(aud) and aud==sorted(aud) and all(x!=r and x in p['projects'] and allowed(p,r,x) for x in aud),'audience grant')
    old=[s['nodes'][x] for x in parents]
    for x in old:
        need(x['domain']==domain and visible(x,r) and allowed(p,x['owner'],r),'parent access')
        need(all(visible(x,a) for a in aud),'no onward disclosure')
    a=artifact(b['artifact'],domain)
    depth=0
    if old:
        depth=1+max(x['depth'] for x in old);need(depth<=8,'generation bound')
        need(transform([x['artifact'] for x in old],b['op'])==a,'transformation mismatch')
    else:need(b['op'] is None,'seed operation')
    # N45 lineage envelope preserved; new ID binds ordered parents, audience and op.
    lineage=create(domain,fingerprint(a),parents,operator=r)
    n={'owner':r,'domain':domain,'parents':parents,'audience':aud,'artifact':a,'op':b['op'],'lineage':lineage,'depth':depth,'metric':metric(a)}
    return fingerprint(n),n
def apply(p,s,r,kind,b):
    need(r in p['projects'],'unknown project')
    if kind=='subscribe':
        strict(b,['domain']);need(b['domain'] in DOMAINS,'domain')
        k=(r,b['domain']);need(k not in s['subs'],'duplicate subscription');s['subs'].add(k);return b['domain']
    if kind=='publish':
        k,n=node(p,s,r,b);need(k not in s['nodes'],'duplicate node');s['nodes'][k]=n;return k
    if kind=='vote':
        strict(b,['node','score','criterion','observation'])
        n=s['nodes'][b['node']]
        need(r in p['panel'] and r!=n['owner'] and visible(n,r) and allowed(p,n['owner'],r),'review access')
        need(b['criterion']=='preference' and n['domain'] in ('music','media'),'preference only')
        need(integer(b['score'],0,100) and isinstance(b['observation'],str) and 1<=len(b['observation'].encode())<=256,'vote')
        k=(b['node'],r);need(k not in s['votes'],'duplicate vote');s['votes'][k]=copy.deepcopy(b);return b['node']
    raise ValueError('unsupported event')
def replay(p,events):
    s={'nodes':{},'subs':set(),'votes':{}};prev=GENESIS
    need(len(events)<=LIMIT,'journal bound')
    for seq,e in enumerate(events,1):
        strict(e,['seq','prev','actor','kind','body','result','sha256'])
        need(e['seq']==seq and e['prev']==prev and fingerprint({k:v for k,v in e.items() if k!='sha256'})==e['sha256'],'journal integrity')
        need(apply(p,s,e['actor'],e['kind'],e['body'])==e['result'],'replay mismatch');prev=e['sha256']
    return s,prev
class Network:
    """Only trusted host code calls methods with authenticated repository identity.
    The same explicit directional I25 exchange grants are used. No policy mutation."""
    def __init__(self, path, policy):
        self.path=Path(path);self.policy=copy.deepcopy(policy);check_policy(self.policy)
        with closing(sqlite3.connect(self.path)) as c,c:
            c.execute('CREATE TABLE IF NOT EXISTS meta (id INTEGER PRIMARY KEY CHECK(id=1), policy TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, body TEXT NOT NULL)')
            c.execute('INSERT OR IGNORE INTO meta VALUES(1,?)',(canonical(self.policy).decode(),))
            need(c.execute('SELECT policy FROM meta WHERE id=1').fetchone()[0]==canonical(self.policy).decode(),'policy differs; new reviewed epoch required')
    def _events(self,c):return [json.loads(x[0]) for x in c.execute('SELECT body FROM events ORDER BY seq')]
    def append(self,r,k,b):
        with closing(sqlite3.connect(self.path,timeout=10)) as c,c:
            c.execute('BEGIN IMMEDIATE');es=self._events(c);s,prev=replay(self.policy,es)
            need(len(es)<LIMIT and len(canonical(b))<=100000,'event budget')
            result=apply(self.policy,s,r,k,b)
            e={'seq':len(es)+1,'prev':prev,'actor':r,'kind':k,'body':b,'result':result}
            e['sha256']=fingerprint(e);c.execute('INSERT INTO events VALUES(?,?)',(e['seq'],canonical(e).decode()))
            return result
    def state(self):
        with closing(sqlite3.connect(self.path)) as c:return replay(self.policy,self._events(c))[0]
    def read(self,r,k):
        need(r in self.policy['projects'],'unknown project');n=self.state()['nodes'][k]
        need(visible(n,r) and allowed(self.policy,n['owner'],r),'read denied');return n
    def feed(self,r):
        need(r in self.policy['projects'],'unknown project');s=self.state()
        return [k for k,n in s['nodes'].items() if visible(n,r) and allowed(self.policy,n['owner'],r) and (r,n['domain']) in s['subs']]
    def remix(self,r,parents,op,audience):
        need(1<=len(parents)<=2,'parents')
        old=[self.read(r,k) for k in parents]
        return self.append(r,'publish',{'domain':old[0]['domain'],'parents':parents,'audience':sorted(audience),'artifact':transform([x['artifact'] for x in old],op),'op':op})
    def consensus(self,r,ids):
        need(isinstance(ids,list) and 2<=len(ids)<=8 and len(set(ids))==len(ids),'candidate set')
        s=self.state();nodes=[self.read(r,k) for k in ids]
        need(nodes[0]['domain'] in ('music','media') and all(n['domain']==nodes[0]['domain'] and n['parents']==nodes[0]['parents'] for n in nodes),'comparable siblings')
        panel=self.policy['panel']
        need(all(n['owner'] not in panel for n in nodes),'independent panel')
        if any((k,v) not in s['votes'] for k in ids for v in panel):return {'status':'pending','winner':None}
        scores={k:sum(s['votes'][k,v]['score'] for v in panel) for k in ids}
        ranked=sorted(scores,key=lambda k:(-scores[k],k));winner=ranked[0] if scores[ranked[0]]>scores[ranked[1]] else None
        return {'status':'preference-only','winner':winner,'score_totals':scores,'panel_size':len(panel),'activated':False}
    def export(self):
        with closing(sqlite3.connect(self.path)) as c:es=self._events(c)
        _,head=replay(self.policy,es);return {'schema':'PULSE/1','policy':self.policy,'events':es,'head':head}
    @classmethod
    def restore(cls,path,record,anchor):
        strict(record,['schema','policy','events','head'])
        need(record['schema']=='PULSE/1' and digest(anchor) and fingerprint(record)==anchor and len(canonical(record))<=12_000_000,'snapshot anchor')
        check_policy(record['policy']);_,head=replay(record['policy'],record['events']);need(head==record['head'],'snapshot head')
        need(not Path(path).exists(),'restore target exists');n=cls(path,record['policy'])
        with closing(sqlite3.connect(n.path)) as c,c:
            c.executemany('INSERT INTO events VALUES(?,?)',[(e['seq'],canonical(e).decode()) for e in record['events']])
        return n
    def metric_to_brain(self,r,k,root):
        # Only own artifact, independent deterministic threshold verification. Not votes.
        n=self.read(r,k);need(n['owner']==r and n['artifact']['type']=='vector','owned vector only')
        inspect(root,r);brain=open_project(root,project_id(r))
        row={'id':'pulse-'+k[:32],'kind':'threshold','description':'verify pulse peak meets minimum amplitude of 1', 'payload':{'value':n['metric']['peak'],'limit':1}}
        return brain.execute(row,role='specialist')
def write_wav(path,n):
    need(n['domain']=='music' and n['artifact']['type']=='vector','music vector required')
    a=n['artifact']['data']
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(struct.pack('<'+'h'*len(a),*a))
