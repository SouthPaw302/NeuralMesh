"""Synthetic data only: local host + hosted prepare/consume, credentials never archived."""
import argparse, copy, json, os, secrets, shutil, subprocess, time, uuid
from pathlib import Path
from orchestrator import *
from nexus import onboard
from lab_runtime import restore,sha_file,make_rows,TEST
A='fixture/neuralmesh';B='fixture/godrender';C='fixture/libertydj'
def prepare(out):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False);root=out/'state'
    for repo in [A,B,C]:onboard(root,repo,commit='a'*40)
    key=secrets.token_bytes(32);other=secrets.token_bytes(32)
    grant={'roles':['chat','specialist','swarm'],'ops':sorted(OPS)}
    policy={'principals':{'atlas':{A:grant,B:{'roles':['specialist'],'ops':['status','exchange']}},'other':{C:grant}},'exchange':[[A,B],[B,C]],'bridge':{A:'a'*40}}
    h=Host(root,policy,{'atlas':key,'other':other})
    tested=[]
    def ck(n,condition):
        assert condition,n;tested.append(n)
    def reject(n,fn):
        try:fn()
        except (PermissionError,ValueError,KeyError):tested.append(n);return
        raise AssertionError(n)
    def req(op,args=None,repo=A,role='chat',principal='atlas',issued=None):
        n=int(time.time()) if issued is None else issued
        return sign({'v':1,'principal':principal,'nonce':uuid.uuid4().hex,'issued':n,'expires':n+90,'repo':repo,'role':role,'op':op,'args':args or {}},key if principal=='atlas' else other)
    e=req('status');ck('authorized status',h.handle(e)['result']['experiences']==0)
    reject('replay denied after host reopen',lambda:Host(root,policy,{'atlas':key}).handle(e))
    bad=req('status');bad['body']['repo']=B;reject('tampered body',lambda:h.handle(bad))
    reject('expired request',lambda:h.handle(req('status',issued=int(time.time())-200)))
    reject('future request',lambda:h.handle(req('status',issued=int(time.time())+200)))
    reject('wrong project',lambda:h.handle(req('status',repo=C)))
    reject('wrong principal project',lambda:h.handle(req('status',principal='other')))
    reject('wrong role',lambda:h.handle(req('status',role='specialist',repo=C)))
    reject('unknown operation',lambda:h.handle(req('shell',{'command':'echo test'})))
    reject('untrusted path',lambda:h.handle(req('snapshot',{'path':'/tmp/other'})))
    reject('wrong target role',lambda:h.handle(req('status',repo=B,role='chat')))
    reject('operation denied',lambda:h.handle(req('snapshot',repo=B,role='specialist')))
    rows=make_rows(TEST,'i30-public',70)
    # First exercise the durable ledger, then the already-qualified process scheduler.
    ck('submit through host',h.handle(req('submit',{'row':rows[0]}))['result']['inserted'])
    ck('idempotent task submission',not h.handle(req('submit',{'row':rows[0]}))['result']['inserted'])
    ck('durable bounded work',h.handle(req('work',{'limit':1},role='swarm'))['result']['worked']==1)
    reject('work budget exceeded',lambda:h.handle(req('work',{'limit':17})))
    compute=h.handle(req('compute',{'rows':rows[1:]},role='specialist'))['result']
    ck('scheduled verified work',compute['verified']==29 and compute['groups']>0 and compute['processes']>0 and not compute['deferred'])
    ck('project memory 30',h.handle(req('status'))['result']['experiences']==30)
    owned=h.brain(A).rows();ids=[p['sha256'] for p in owned[:3]]
    reject('unapproved target',lambda:h.handle(req('exchange',{'destination':C,'sha256':ids})))
    reject('missing packet',lambda:h.handle(req('exchange',{'destination':B,'sha256':['0'*64]})))
    x=h.handle(req('exchange',{'destination':B,'sha256':ids}))['result']
    ck('explicit selected exchange',x['inserted']==3 and len(h.brain(B).rows())==3)
    ck('deduplicated exchange',h.handle(req('exchange',{'destination':B,'sha256':ids}))['result']['inserted']==0)
    reject('nontransitive exchange',lambda:h.handle(req('exchange',{'destination':C,'sha256':ids},repo=B,role='specialist')))
    ck('third project isolated',len(h.brain(C).rows())==0)
    ck('manifest grants unchanged',inspect(root,B)['allowed_sources']==[])
    plan=h.handle(req('bridge-plan',{'base':'a'*40}))['result']
    ck('existing broker plan only',plan['request']['op']=='check' and plan['status']=='plan-only')
    reject('wrong main base',lambda:h.handle(req('bridge-plan',{'base':'b'*40})))
    # Test actual server-side Node subprocess using a short-lived fixture key.
    pp=out/'policy.json';pp.write_text(json.dumps(policy));env=dict(os.environ,NEXUS_ORCHESTRATION_ENABLED='1',NEXUS_STATE_ROOT=str(root),NEXUS_POLICY_PATH=str(pp),NEXUS_PYTHON=sys.executable,NEXUS_KEY_ATLAS=key.hex())
    js=HERE/'host-adapter.mjs'
    q=req('status')
    code='import {invokeNexus} from '+json.dumps(js.as_uri())+';const q='+json.dumps(q)+';console.log(JSON.stringify(await invokeNexus(q)));'
    r=json.loads(subprocess.check_output(['node','--input-type=module','-e',code],env=env,timeout=30))
    ck('node host adapter end to end',r['result']['experiences']==30)
    pp.unlink()
    # Snapshot only the synthetic source project (no host authorization key or replay journal).
    snap=h.handle(req('snapshot'))['result'];src=root/'snapshots'/snap['file'];shutil.copyfile(src,out/'checkpoint.zip')
    handoff={'repo':A,'project':project_id(A),'anchor':snap['anchor'],'sha256':snap['sha256'],'export_sha':h.brain(A).export()['sha256'],'job_counts':Ledger(h.brain(A)).counts(),'experience_count':30}
    (out/'handoff.json').write_bytes(canonical(handoff))
    result={'checks':tested,'passed':len(tested),'compute':compute,'exchange_inserted':x['inserted'],'handoff':handoff,'runtime':'synthetic fixture only','github_run':os.getenv('GITHUB_RUN_ID')}
    (out/'evidence.json').write_bytes(canonical(result));print(json.dumps(result,indent=2))
def consume(archive,handoff,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);m=json.loads(Path(handoff).read_text())
    assert sha_file(archive)==m['sha256']
    b=restore(archive,m['anchor'],out/'state')
    assert b.project==m['project'] and inspect(out/'state',m['repo'])['experiences']==m['experience_count']
    assert b.export()['sha256']==m['export_sha'] and Ledger(b).counts()==m['job_counts']
    # Recompute receipts on the fresh host without sharing the previous host key.
    for p in b.rows():assert b.execute(p['data']['row'])['sha256']==p['sha256']
    report={'sha256':m['sha256'],'export_sha':b.export()['sha256'],'verified':len(b.rows()),'durable_job_counts':Ledger(b).counts(),'github_run':os.getenv('GITHUB_RUN_ID'),'github_job':os.getenv('GITHUB_JOB')}
    (out/'evidence.json').write_bytes(canonical(report));print(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','consume']);p.add_argument('--out',required=True);p.add_argument('--archive');p.add_argument('--handoff');q=p.parse_args()
    if q.action=='prepare':prepare(q.out)
    else:consume(q.archive,q.handoff,q.out)
