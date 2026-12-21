import argparse, copy, json, subprocess, sys, time, os
from pathlib import Path
from lab import *
from lab_runtime import install, snapshot, restore
from pulse import create, feedback
from engine import TRAIN, TEST
def run(out):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    checks=[]
    def check(label,condition):
        if not condition:raise AssertionError(label)
        checks.append(label)
    def reject(label,fn):
        try:fn()
        except (ValueError,KeyError,PermissionError):checks.append(label);return
        raise AssertionError(label)
    base=NeuralRouter();base.fit(make_rows(TRAIN,'base',1))
    root=out/'state';b=install(root,'neuralmesh',router=base)
    l=Ledger(b);rows=make_rows(TEST,'task',250)
    for r in rows:check('submit:'+r['id'],l.submit(r))
    check('duplicate submission suppressed',not l.submit(rows[0]))
    conflict=dict(rows[0],description='conflicting task')
    reject('conflicting identity',lambda:l.submit(conflict))
    # Separate child process claims a job and exits without completing.
    child="""import sys,json;sys.path.insert(0,sys.argv[1]);from lab import Ledger,open_project;print(json.dumps(Ledger(open_project(sys.argv[2],'neuralmesh')).claim(.15)))"""
    row,token=json.loads(subprocess.check_output([sys.executable,'-c',child,str(ROOT),str(root)],timeout=15))
    time.sleep(.2);l=Ledger(open_project(root,'neuralmesh'))
    recovered,new_token=l.claim(30)
    check('restart recovers expired job',recovered==row and new_token!=token)
    p=collaborate(b,row,{'incorrect':True})
    check('independent worker rejects incorrect proposal',p['proposal_agrees'] is False)
    reject('expired owner fenced',lambda:l.finish(row,token,p['packet']))
    bad=copy.deepcopy(p['packet']);bad['data']['receipt']['result']={'wrong':1}
    reject('tampered receipt rejected',lambda:l.finish(row,new_token,bad))
    l.finish(row,new_token,p['packet'])
    reject('duplicate completion fenced',lambda:l.finish(row,new_token,p['packet']))
    check('all remaining jobs complete',l.work()==29)
    check('30 jobs durably complete',Ledger(open_project(root,'neuralmesh')).counts()=={'done':30})
    check('30 experiences persisted',len(b.rows())==30)
    # Retry cap: independent abandoned job exhausts three leases.
    exhausted=dict(rows[0],id='exhausted');l.submit(exhausted)
    for _ in range(3):
        check('retry lease available',l.claim(.01)[0]==exhausted);time.sleep(.03)
    check('retry cap',l.claim() is None and l.counts()['failed']==1)
    r2=NeuralRouter(seed=411);r2.fit(make_rows(TRAIN,'other',1))
    peer=install(root,'godrender',scopes=['neuralmesh'],router=r2)
    bundle=b.export();check('explicit federation',peer.ingest(bundle,expected_sha=bundle['sha256'])==30)
    check('duplicate federation',peer.ingest(bundle,expected_sha=bundle['sha256'])==0)
    unauthorized=install(root,'libertydj')
    reject('source authorization',lambda:unauthorized.ingest(bundle,expected_sha=bundle['sha256']))
    benchmark=federated_score([b,peer],rows)
    resources=bench_resources(rows)
    check('memoization preserves results and cuts calls',resources['actual_computations']==30 and resources['requests']==90)
    holdout=make_rows({
        'arithmetic':['accumulate quantities','calculate aggregate numbers','add all entries'],
        'descriptive':['analyze central tendency and spread','summarize statistical variance','compute dataset average'],
        'digest':['cryptographic fingerprint text','hash supplied string','checksum for data'],
        'temperature':['convert thermal degrees','celsius into kelvin','convert to fahrenheit degrees'],
        'dot_product':['scalar vector multiplication','sum componentwise products','calculate inner vector product'],
        'threshold':['test minimum requirement','compare against boundary','check numeric target']
    },'heldout',800)
    train=[r['id'] for r in rows]
    model=experiment(b,train,holdout,out/'model')
    reject('training leakage rejected',lambda:experiment(b,train,[rows[0]],out/'invalid'))
    check('candidate not auto-promoted',not model['promoted'])
    check('real weights changed',sha_file(out/'model/baseline.npz')!=model['checkpoint_sha256'])
    check('active weights untouched',route_score(b.router,holdout)==model['baseline'])
    memory=consolidate(b);check('memory provenance',memory['owned']==30 and consolidate(peer)['imported']==30)
    snap=snapshot(root,'neuralmesh',out/'snapshots');b2=restore(snap['path'],snap['anchor'],out/'restored')
    check('restored ledger and memory',Ledger(b2).counts()==l.counts() and consolidate(b2)==memory)
    original=create('music','a'*64,operator='fixture');remix=create('music','b'*64,[original['sha256']],operator='fixture')
    f=feedback(remix,'human-preference','listener preferred remix','c'*64)
    check('pulse lineage',remix['data']['parents']==[original['sha256']] and not f['data']['verified'])
    reject('popularity not scientific verification',lambda:feedback(create('science','d'*64,operator='fixture'),'human-preference','popular','e'*64))
    js=(ROOT/'host-hook.mjs').as_uri()
    script=f"""import {{nexusJob}} from {json.dumps(js)};
const env={{NEXUS_RUNTIME_ENABLED:'1',NEXUS_STATE_ROOT:{json.dumps(str(root))},NEXUS_PYTHON:{json.dumps(sys.executable)}}};
for(const role of ['chat','specialist','swarm']){{
 const ctx={{authorized:true,recordExperience:true,role}};
 if((await nexusJob('status',null,ctx,env)).done!==30)process.exit(1);
 if(await nexusJob('status',null,{{...ctx,authorized:false}},env)!==null)process.exit(2);
 if(await nexusJob('status',null,ctx,{{}})!==null)process.exit(3);
}}"""
    subprocess.run(['node','--input-type=module','-e',script],check=True,timeout=45)
    check('three host roles opt in and deny unauthorized',True)
    report={'checks':checks,'passed':len(checks),'jobs':l.counts(),'federated':benchmark,'resources':resources,'model':model,'memory':memory,'checkpoint':snap,'pulse':{'original':original,'remix':remix,'feedback':f},'limitations':['synthetic typed tasks only','host hook not deployed','OpenAI disabled','no LLM fine-tuning','pulse lineage fixture not network','no unattended research or external dispatch']}
    (out/'evidence.json').write_bytes(canonical(report));print(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);run(p.parse_args().out)
