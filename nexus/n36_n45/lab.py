"""Nexus final batch: bounded host-operated research and durable typed jobs."""
import argparse, json, os, sqlite3, sys, time, uuid, hashlib, subprocess
from pathlib import Path
from contextlib import closing, contextmanager
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'n30_1_n35'))
from lab_runtime import (Brain, name, row_validate, canonical, fingerprint, check_packet,
    open_project, NeuralRouter, make_rows, TRAIN, TEST, schedule, caps, sha_file)
from engine import receipt_for, checked, route_score, expected, equal
from federation import packet

class Ledger:
    def __init__(self, brain):
        self.brain=brain
        with self.tx() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS jobs_v4(
            id TEXT PRIMARY KEY, row TEXT NOT NULL, status TEXT NOT NULL,
            lease TEXT, until REAL, attempts INTEGER NOT NULL DEFAULT 0,
            result TEXT)""")
    @contextmanager
    def tx(self):
        with closing(self.brain.connect()) as c, c:
            c.execute('BEGIN IMMEDIATE')
            yield c
    def submit(self,row):
        row_validate(row); raw=canonical(row).decode()
        with self.tx() as c:
            old=c.execute('SELECT row FROM jobs_v4 WHERE id=?',(row['id'],)).fetchone()
            if old and old[0]!=raw:raise ValueError('conflicting task id')
            return bool(c.execute("INSERT OR IGNORE INTO jobs_v4(id,row,status) VALUES(?,?,'queued')",(row['id'],raw)).rowcount)
    def claim(self,seconds=30):
        if not 0<seconds<=120:raise ValueError('lease duration')
        now=time.time()
        with self.tx() as c:
            c.execute("UPDATE jobs_v4 SET status='failed',lease=NULL WHERE status='running' AND until<=? AND attempts>=3",(now,))
            r=c.execute("SELECT id,row FROM jobs_v4 WHERE status='queued' OR (status='running' AND until<=? AND attempts<3) ORDER BY id LIMIT 1",(now,)).fetchone()
            if not r:return None
            token=uuid.uuid4().hex
            c.execute("UPDATE jobs_v4 SET status='running',lease=?,until=?,attempts=attempts+1 WHERE id=?",(token,now+seconds,r[0]))
            return json.loads(r[1]),token
    def finish(self,row,token,p):
        if not check_packet(p) or p['data']['row']!=row or p['data']['source']!=self.brain.project:raise ValueError('invalid result')
        with self.tx() as c:
            j=c.execute('SELECT row,status,lease,until FROM jobs_v4 WHERE id=?',(row['id'],)).fetchone()
            if not j or j[:3]!=(canonical(row).decode(),'running',token) or j[3]<=time.time():raise ValueError('stale lease')
            old=c.execute('SELECT sha FROM experiences WHERE source=? AND task=?',(self.brain.project,row['id'])).fetchone()
            if old and old[0]!=p['sha256']:raise ValueError('experience conflict')
            c.execute('INSERT OR IGNORE INTO experiences VALUES(?,?,?,?)',(p['sha256'],self.brain.project,row['id'],canonical(p).decode()))
            c.execute("UPDATE jobs_v4 SET status='done',result=?,lease=NULL,until=NULL WHERE id=?",(canonical(p).decode(),row['id']))
    def counts(self):
        with closing(self.brain.connect()) as c:return dict(c.execute('SELECT status,count(*) FROM jobs_v4 GROUP BY status'))
    def work(self,limit=64):
        if not 1<=limit<=64:raise ValueError('work limit')
        n=0
        for _ in range(limit):
            item=self.claim()
            if item is None:break
            row,token=item
            result=collaborate(self.brain,row)
            self.finish(row,token,result['packet']);n+=1
        return n

def collaborate(brain,row,proposal=None):
    """Existing typed worker and independent reference; proposals cannot override receipt."""
    row_validate(row)
    r=receipt_for(row)
    if not checked(row,r):raise ValueError('reference disagreement')
    return {'packet':packet(brain.project,row,r),'proposal_agrees':None if proposal is None else equal(proposal,r['result'])}

def federated_score(brains,rows):
    if not 1<=len(brains)<=10 or not 1<=len(rows)<=64:raise ValueError('benchmark bound')
    # Each project predicts separately. Majority cannot substitute for verification.
    scores={b.project:route_score(b.router,rows) for b in brains}
    votes=[]
    for row in rows:
        v=[b.route(row['description']) for b in brains]
        choice=next((x for x in set(v) if x is not None and v.count(x)>len(v)/2),None)
        votes.append(choice==row['kind'])
    return {'individual':scores,'majority_correct':sum(votes),'total':len(rows)}

def bench_resources(rows):
    """Reuse N32 scheduler and measure exact-result memoization within one bounded batch."""
    requests=[{'id':r['id'],'kind':r['kind'],'model':'typed-v1','bytes':1024,'units':1,'priority':'normal'} for r in rows]
    plan=schedule(requests,caps(ROOT),max_workers=4)
    t=time.perf_counter(); base=[receipt_for(r)['result'] for r in rows for _ in range(3)];cold=time.perf_counter()-t
    t=time.perf_counter();memo={};out=[]
    for r in rows:
        for _ in range(3):
            key=fingerprint({'kind':r['kind'],'payload':r['payload']})
            if key not in memo:memo[key]=receipt_for(r)['result']
            out.append(memo[key])
    warm=time.perf_counter()-t
    if base!=out:raise ValueError('cache changed results')
    return {'baseline_seconds':cold,'memo_seconds':warm,'requests':len(out),'actual_computations':len(memo),'plan':plan}

def consolidate(brain):
    """Verified own/explicitly imported evidence, not unverified chat, deduped by hash."""
    rows=brain.rows();owned=[p for p in rows if p['data']['source']==brain.project]
    return {'project':brain.project,'owned':len(owned),'imported':len(rows)-len(owned),
            'anchor':fingerprint([p['sha256'] for p in rows]),'packets':[p['sha256'] for p in rows]}

def experiment(brain,train_ids,holdout,out):
    """Nexus-1 candidate: real incremental training of the existing small router."""
    if not brain.router or not 1<=len(train_ids)<=64 or not 1<=len(holdout)<=64:raise ValueError('experiment bound')
    if len(set(train_ids))!=len(train_ids):raise ValueError('duplicate ids')
    own={p['data']['row']['id']:p['data']['row'] for p in brain.rows() if p['data']['source']==brain.project}
    fresh=[own[i] for i in train_ids]
    for r in holdout:row_validate(r)
    excluded=set(brain.router.trained)|set(own)|{r['id'] for r in fresh}
    replay=make_rows(TRAIN,'nexus-public-replay',1)
    phrases={r['description'].strip().lower() for r in list(own.values())+replay}
    if any(r['id'] in excluded or r['description'].strip().lower() in phrases for r in holdout):raise ValueError('holdout leakage')
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    baseline=route_score(brain.router,holdout)
    brain.router.save(out/'baseline.npz');candidate=NeuralRouter.load(out/'baseline.npz')
    control=NeuralRouter.load(out/'baseline.npz');control.fit(replay,epochs=80)
    control_score=route_score(control,holdout)
    t=time.perf_counter();candidate.fit(replay+fresh,epochs=80);elapsed=time.perf_counter()-t
    candidate.save(out/'nexus-1-candidate.npz')
    restored=NeuralRouter.load(out/'nexus-1-candidate.npz')
    score=route_score(restored,holdout)
    regression=make_rows(TEST,'nexus-regression',400)
    breg=route_score(brain.router,regression);creg=route_score(restored,regression)
    # No automatic activation even on a win; explicit host review remains required.
    report={'hypothesis':'verified project experience improves route accuracy without regression','baseline':baseline,'candidate':score,'replay_only_control':control_score,'total':len(holdout),'regression_baseline':breg,'regression_candidate':creg,'regression_total':len(regression),'regression_note':'legacy TEST phrases used as replay/retention check; not independent holdout','eligible_for_review':score>max(baseline,control_score) and creg>=breg,'promoted':False,'train_count':len(fresh),'seconds':elapsed,'parameters':sum(x.size for x in (candidate.w,candidate.b,candidate.v,candidate.c)),'checkpoint_sha256':sha_file(out/'nexus-1-candidate.npz')}
    (out/'experiment.json').write_bytes(canonical(report));return report

def main():
    a=argparse.ArgumentParser();a.add_argument('op',choices=['submit','work','status','memory']);a.add_argument('--root',required=True);a.add_argument('--project',required=True);q=a.parse_args()
    # Host supplies trusted project and root; no model-selected external dispatch.
    b=open_project(q.root,name(q.project));l=Ledger(b)
    if q.op=='submit':
        raw=sys.stdin.buffer.read(1_000_001)
        if len(raw)>1_000_000:raise ValueError('input too large')
        out={'inserted':l.submit(json.loads(raw))}
    elif q.op=='work':out={'worked':l.work()}
    elif q.op=='status':out=l.counts()
    else:out=consolidate(b)
    print(json.dumps(out))
if __name__=='__main__':main()
