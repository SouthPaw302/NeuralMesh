"""Scoped signed brain packets over an operator-selected transport. Ed25519 via OpenSSL."""
import base64,json,os,re,secrets,sqlite3,subprocess,sys,tempfile,time
from contextlib import closing
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integration_51_60'))
from specialists import SpecialistHost
from nexus import repo_id,project_id,inspect
from lab_runtime import open_project,Brain,canonical,fingerprint,sha_file
from federation import check_packet
from orchestrator import strict,require
MAX=128000
def need(v,msg):
    if not v:raise ValueError(msg)
def keygen(path):
    path=Path(path);path.mkdir(mode=0o700,parents=True,exist_ok=False)
    private=path/'private.pem';public=path/'public.pem'
    subprocess.run(['openssl','genpkey','-algorithm','ED25519','-out',str(private)],check=True,capture_output=True,timeout=10)
    private.chmod(0o600)
    subprocess.run(['openssl','pkey','-in',str(private),'-pubout','-out',str(public)],check=True,capture_output=True,timeout=10)
    return private,public
def crypt(body,key,sig=None):
    data=canonical(body);need(len(data)<=MAX,'size')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);(p/'body').write_bytes(data)
        if sig is None:
            subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(key),'-in',str(p/'body'),'-out',str(p/'sig')],check=True,capture_output=True,timeout=10)
            return base64.b64encode((p/'sig').read_bytes()).decode()
        need(isinstance(sig,str) and len(sig)==88,'signature format')
        try:raw=base64.b64decode(sig,validate=True)
        except ValueError:raise ValueError('signature format')
        need(len(raw)==64,'signature length');(p/'sig').write_bytes(raw)
        r=subprocess.run(['openssl','pkeyutl','-verify','-rawin','-pubin','-inkey',str(key),'-in',str(p/'body'),'-sigfile',str(p/'sig')],capture_output=True,timeout=10)
        need(r.returncode==0,'invalid signature')
def export(root,origin,dest,ids,key,public,grants,*,now=None):
    need(repo_id(origin)==origin and repo_id(dest)==dest and origin!=dest and [origin,dest] in grants,'directed grant')
    inspect(root,origin);b=open_project(root,project_id(origin))
    need(isinstance(ids,list) and 1<=len(ids)<=16 and len(set(ids))==len(ids),'selected packet hashes')
    own={p['sha256']:p for p in b.rows() if p['data']['source']==b.project}
    need(all(x in own for x in ids),'only owned packets')
    t=int(time.time()) if now is None else now
    body={'v':1,'origin':origin,'destination':dest,'nonce':secrets.token_hex(16),'issued':t,'expires':t+600,'key_sha256':sha_file(public),'packets':[own[x] for x in ids]}
    return {'body':body,'signature':crypt(body,key)}
def verify(envelope,dest,grants,trusted,*,now=None):
    strict(envelope,['body','signature']);need(len(canonical(envelope))<=MAX,'envelope size')
    b=envelope['body'];strict(b,['v','origin','destination','nonce','issued','expires','key_sha256','packets'])
    r=b['origin'];need(b['v']==1 and r!=dest and b['destination']==dest and repo_id(r)==r and repo_id(dest)==dest and [r,dest] in grants,'destination/grant')
    need(re.fullmatch('[0-9a-f]{32}',b['nonce']) is not None,'nonce')
    t=int(time.time()) if now is None else now
    need(type(b['issued']) is int and type(b['expires']) is int and b['issued']<=t+5 and t<b['expires']<=b['issued']+600,'expired/future transfer')
    need(r in trusted,'unknown origin')
    pub,anchor=trusted[r];need(sha_file(pub)==anchor==b['key_sha256'],'public key pin')
    crypt(b,pub,envelope['signature'])
    ps=b['packets'];need(isinstance(ps,list) and 1<=len(ps)<=16,'packet bound')
    need(all(check_packet(p) and p['data']['source']==project_id(r) for p in ps),'invalid or transitive packet')
    need(len({p['sha256'] for p in ps})==len(ps),'duplicate packet')
    return b
def ingest(root,dest,envelope,grants,trusted,*,now=None):
    b=verify(envelope,dest,grants,trusted,now=now);inspect(root,dest)
    brain=open_project(root,project_id(dest));sha=fingerprint(envelope)
    # Atomic durable import and transfer nonce reservation in the same existing brain DB.
    with closing(brain.connect()) as c,c:
        c.execute('BEGIN IMMEDIATE')
        c.execute('CREATE TABLE IF NOT EXISTS federated_inbox (origin TEXT, nonce TEXT, digest TEXT, receipt TEXT, PRIMARY KEY(origin,nonce))')
        old=c.execute('SELECT digest,receipt FROM federated_inbox WHERE origin=? AND nonce=?',(b['origin'],b['nonce'])).fetchone()
        if old:
            need(old[0]==sha,'nonce conflict')
            return {'duplicate':True,'receipt':json.loads(old[1])}
        n=0
        for p in b['packets']:
            d=p['data'];row=d['row'];prior=c.execute('SELECT sha FROM experiences WHERE source=? AND task=?',(d['source'],row['id'])).fetchone()
            need(not prior or prior[0]==p['sha256'],'experience conflict')
            n+=c.execute('INSERT OR IGNORE INTO experiences VALUES(?,?,?,?)',(p['sha256'],d['source'],row['id'],canonical(p).decode())).rowcount
        receipt={'origin':b['origin'],'destination':dest,'transfer':sha,'inserted':n,'packets':[p['sha256'] for p in b['packets']]}
        c.execute('INSERT INTO federated_inbox VALUES(?,?,?,?)',(b['origin'],b['nonce'],sha,canonical(receipt).decode()))
        return {'duplicate':False,'receipt':receipt}
class FederationHost(SpecialistHost):
    operations=SpecialistHost.operations|{'federation-export','federation-import','federation-read'}
    def __init__(self,*args,signing,trusted,**kwargs):
        super().__init__(*args,**kwargs);self.signing=signing;self.trusted=trusted
    def _run(self,b):
        if b['op'] not in ('federation-export','federation-import','federation-read'):return super()._run(b)
        r=b['repo'];a=b['args'];grants=self.policy['exchange']
        if b['op']=='federation-read':
            strict(a,['origin','sha256']);require([a['origin'],r] in grants,'read grant denied')
            require(isinstance(a['sha256'],list) and 1<=len(a['sha256'])<=16 and len(set(a['sha256']))==len(a['sha256']),'explicit hashes')
            rows={p['sha256']:p for p in self.brain(r).rows() if p['data']['source']==project_id(a['origin'])}
            require(all(x in rows for x in a['sha256']),'not scoped packet')
            return [rows[x] for x in a['sha256']]
        require(b['role'] in ('specialist','swarm'),'federation role denied')
        if b['op']=='federation-export':
            strict(a,['destination','sha256']);require(r in self.signing,'no source key')
            private,public=self.signing[r]
            return export(self.root,r,a['destination'],a['sha256'],private,public,grants,now=int(self.clock()))
        strict(a,['envelope'])
        return ingest(self.root,r,a['envelope'],grants,self.trusted,now=int(self.clock()))
