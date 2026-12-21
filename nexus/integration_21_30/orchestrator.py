"""Additive trusted-host boundary; no web login, arbitrary command or implicit dispatch."""
import argparse, hashlib, hmac, json, os, re, sqlite3, sys, time
from pathlib import Path
from contextlib import closing
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'integration_01_10'),str(HERE.parent/'n36_n45')]
from nexus import repo_id,project_id,inspect
from lab import Ledger
from lab_runtime import Brain,open_project,snapshot,canonical,fingerprint,caps,schedule,execute_plan,row_validate
OPS={'submit','work','status','compute','exchange','snapshot','bridge-plan'}
ROLES={'chat','specialist','swarm'}
MAX=128_000
def require(ok,msg):
    if not ok:raise PermissionError(msg)
def strict(d,keys):
    if not isinstance(d,dict) or set(d)!=set(keys):raise ValueError('unexpected fields')
def hexstr(v,n):
    return isinstance(v,str) and re.fullmatch('[0-9a-f]{'+str(n)+'}',v) is not None
def sign(body,key):
    if not isinstance(key,bytes) or len(key)<32:raise ValueError('host key too short')
    return {'body':body,'mac':hmac.new(key,canonical(body),hashlib.sha256).hexdigest()}
class Host:
    operations=OPS
    def __init__(self,root,policy,keys,*,clock=time.time):
        self.root=Path(root).resolve();self.policy=policy;self.keys=keys;self.clock=clock
        if not self.root.is_dir():raise ValueError('existing host state root required')
        strict(policy,['principals','exchange','bridge'])
        self.replay=self.root/'orchestration.sqlite'
        with closing(sqlite3.connect(self.replay)) as c,c:
            c.execute('CREATE TABLE IF NOT EXISTS requests (principal TEXT, nonce TEXT, digest TEXT, state TEXT, PRIMARY KEY(principal,nonce))')
    def _authenticate(self,envelope):
        strict(envelope,['body','mac']);b=envelope['body']
        strict(b,['v','principal','nonce','issued','expires','repo','role','op','args'])
        if len(canonical(envelope))>MAX:raise ValueError('request too big')
        require(b['v']==1 and isinstance(b['principal'],str) and hexstr(b['nonce'],32),'bad identity')
        key=self.keys.get(b['principal']);require(key is not None,'unknown principal')
        require(hexstr(envelope['mac'],64) and hmac.compare_digest(sign(b,key)['mac'],envelope['mac']),'invalid host MAC')
        now=self.clock()
        require(type(b['issued']) is int and type(b['expires']) is int and b['issued']<=now+5 and now<b['expires']<=b['issued']+120,'expired or invalid time')
        repo=repo_id(b['repo']);require(repo==b['repo'],'noncanonical repo')
        grant=self.policy['principals'].get(b['principal'],{}).get(repo,{})
        require(b['role'] in ROLES and b['role'] in grant.get('roles',[]),'role/project denied')
        require(b['op'] in self.operations and b['op'] in grant.get('ops',[]),'operation denied')
        require(isinstance(b['args'],dict),'bad args')
        # A nonce may be used once. Reserve before effects; failure/interrupt is reconciled
        # manually, never silently replayed. Durable host ledger is outside project snapshots.
        with closing(sqlite3.connect(self.replay,timeout=10)) as c,c:
            try:c.execute('INSERT INTO requests VALUES(?,?,?,?)',(b['principal'],b['nonce'],fingerprint(b),'accepted'))
            except sqlite3.IntegrityError:raise PermissionError('replay denied')
        return b
    def handle(self,envelope):
        b=self._authenticate(envelope)
        try:
            result=self._run(b)
        except Exception:
            self._state(b,'failed');raise
        self._state(b,'done')
        return {'request':b['nonce'],'repo':b['repo'],'op':b['op'],'result':result}
    def _state(self,b,state):
        with closing(sqlite3.connect(self.replay,timeout=10)) as c,c:
            c.execute('UPDATE requests SET state=? WHERE principal=? AND nonce=?',(state,b['principal'],b['nonce']))
    def brain(self,repo):
        inspect(self.root,repo)
        return open_project(self.root,project_id(repo))
    def _run(self,b):
        repo,op,a=b['repo'],b['op'],b['args']
        brain=self.brain(repo);l=Ledger(brain)
        if op=='status':
            strict(a,[]);return {'jobs':l.counts(),'experiences':len(brain.rows())}
        if op=='submit':
            strict(a,['row']);return {'inserted':l.submit(a['row'])}
        if op=='work':
            strict(a,['limit'])
            if type(a['limit']) is not int or not 1<=a['limit']<=16:raise ValueError('work bound')
            return {'worked':l.work(a['limit'])}
        if op=='compute':
            strict(a,['rows'])
            rows=a['rows']
            if not isinstance(rows,list) or not 1<=len(rows)<=32:raise ValueError('compute bound')
            for row in rows:row_validate(row)
            requests=[{'id':r['id'],'kind':r['kind'],'model':'typed-v1','bytes':1048576,'units':1,'priority':'normal'} for r in rows]
            plan=schedule(requests,caps(self.root),max_workers=4,remote_budget=0)
            result=execute_plan(brain,rows,plan)
            return {'verified':result['verified'],'processes':len(result['pids']),'deferred':plan['deferred'],'groups':len(plan['groups'])}
        if op=='exchange':
            strict(a,['destination','sha256'])
            dest=repo_id(a['destination']);ids=a['sha256']
            require([repo,dest] in self.policy['exchange'] and dest!=repo,'exchange direction denied')
            require(isinstance(ids,list) and 1<=len(ids)<=16 and all(hexstr(x,64) for x in ids) and len(set(ids))==len(ids),'explicit packet selection required')
            own={p['sha256']:p for p in brain.rows() if p['data']['source']==brain.project}
            require(all(i in own for i in ids),'not project-owned')
            target=self.brain(dest)
            # Authenticated caller + explicit host grant + exact selection. Existing
            # manifest is not rewritten; the narrower capability is only for this import.
            target=Brain(self.root,target.project,target.router,allowed_sources=[brain.project])
            data={'schema':'NEXUS/2','project':brain.project,'packets':[own[i] for i in ids]}
            sha=fingerprint(data)
            n=target.ingest({'data':data,'sha256':sha},expected_sha=sha)
            return {'inserted':n,'sha256':sha,'destination':dest}
        if op=='snapshot':
            strict(a,[])
            f=snapshot(self.root,brain.project,self.root/'snapshots')
            return {'anchor':f['anchor'],'sha256':f['sha256'],'file':Path(f['path']).name}
        if op=='bridge-plan':
            strict(a,['base'])
            # Existing reviewed-main bridge only. Host-pinned approved base, never supplied commands.
            base=self.policy['bridge'].get(repo)
            require(hexstr(base,40) and a['base']==base,'repo/base not approved')
            return {'transport':'existing GitHub jobs/requests v1','request':{'v':1,'id':b['nonce'],'op':'check','base':base},'status':'plan-only'}
        raise ValueError('unknown operation')
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--policy',required=True);q=p.parse_args()
    # Trusted server owns policy file and key mapping, separate from signed request data.
    policy=json.loads(Path(q.policy).read_text());keys={};env_names=set()
    for principal in policy['principals']:
        name='NEXUS_KEY_'+principal.upper().replace('-','_')
        if not re.fullmatch('[A-Z0-9_]+',name) or name in env_names:raise ValueError('invalid or colliding principal name')
        env_names.add(name)
        val=os.getenv(name)
        if val:keys[principal]=bytes.fromhex(val)
    raw=sys.stdin.buffer.read(MAX+1)
    if len(raw)>MAX:raise ValueError('oversized request')
    print(json.dumps(Host(q.root,policy,keys).handle(json.loads(raw)),allow_nan=False))
if __name__=='__main__':main()
