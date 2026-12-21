"""Continue I50 journal with real trained-router decisions and specialist computations."""
import argparse,json,os,secrets,sys,time,zipfile,shutil
from specialists import *
from network import fingerprint,canonical,write_wav
from nexus import onboard,project_id,inspect
from lab_runtime import restore,snapshot,make_rows,TRAIN
from engine import checked
from orchestrator import sign
A='fixture/libertydj';B='fixture/godrender';C='fixture/neuralmesh';D='fixture/oringo';E='fixture/private';F='fixture/possiblyengine'
def load(p):return json.loads(Path(p).read_bytes())
def save(p,x):Path(p).write_bytes(canonical(x))
def run(folder,out,router=None,router_sha=None):
    folder=Path(folder);out=Path(out);out.mkdir(parents=True,exist_ok=False);root=out/'projects';root.mkdir()
    h=load(folder/'handoff.json');record=load(folder/'pulse.json');p=record['policy']
    need(sha_file(folder/'brain.zip')==h['brain_sha256'],'prior brain hash')
    restored=restore(folder/'brain.zip',h['brain_anchor'],root)
    for r in p['projects']:
        if project_id(r)!=restored.project:onboard(root,r)
    n=Network.restore(root/'pulse.sqlite',record,h['anchor'])
    if router:
        need(router_sha is not None and sha_file(router)==router_sha,'pinned router')
        shutil.copyfile(router,out/'router.npz')
    else:
        m=NeuralRouter();m.fit(make_rows(TRAIN,'i60-fixture',1));m.save(out/'router.npz')
        router_sha=sha_file(out/'router.npz')
    key=secrets.token_bytes(32);policy={'principals':{'host':{r:{'roles':['chat','specialist'],'ops':['pulse','specialist-run','specialist-status']} for r in p['projects']}},'exchange':p['exchange'],'bridge':{}}
    registry={A:['living-fx','software-digest'],F:['math-analysis']}
    def start():return SpecialistHost(root,policy,{'host':key},p,registry,out/'router.npz',router_sha,clock=lambda:1000)
    host=start();checks=[]
    def ck(k,v):assert v,k;checks.append(k)
    def reject(k,f):
        try:f()
        except (ValueError,PermissionError,KeyError,TypeError):checks.append(k);return
        raise AssertionError(k)
    def req(r,role,op,args):
        return sign({'v':1,'principal':'host','nonce':secrets.token_hex(16),'issued':999,'expires':1050,'repo':r,'role':role,'op':op,'args':args},key)
    def call(r,role,op,args):return host.handle(req(r,role,op,args))['result']
    def task(r,k,node,target=None,aud=[],role='specialist'):
        return call(r,role,'specialist-run',{'specialist':k,'node':node,'target':target,'audience':aud})
    def seed(r,d,a,aud):return call(r,'specialist','pulse',{'action':'publish','body':{'domain':d,'parents':[],'audience':sorted(aud),'artifact':a,'op':None}})
    ck('I50 journal exact restore',n.export()==record)
    ck('I50 brain exact receipt restored',len(restored.rows())==1 and restored.rows()[0]['sha256']==h['metric_packet'])
    ck('actual pinned weight load',sha_file(out/'router.npz')==router_sha)
    reject('chat cannot run specialist',lambda:task(A,'living-fx',h['child'],10000,[B,C,D],role='chat'))
    reject('unregistered specialist',lambda:task(B,'living-fx',h['child'],10000,[A,C,D]))
    reject('private project cannot run specialist',lambda:task(E,'software-digest',h['child']))
    reject('invalid target',lambda:task(A,'living-fx',h['child'],50000,[B,C,D]))
    fx=task(A,'living-fx',h['child'],10000,[B,C,D]);v=fx['plan']
    ck('FX real learned route',v['kind']=='threshold')
    ck('real gain better objective',abs(v['after_peak']-10000)<abs(v['before_peak']-10000))
    ck('verified objective packet',fx['packet']['data']['receipt']['result']['passed'])
    ck('generation three lineage',n.read(B,fx['output'])['depth']==3 and n.read(B,fx['output'])['parents']==[h['child']])
    ck('specialist output delivered',fx['output'] in n.feed(C))
    ck('idempotent repeat',task(A,'living-fx',h['child'],10000,[B,C,D])==fx)
    reject('cross-domain mismatch',lambda:task(A,'software-digest',h['child']))
    math=seed(F,'math',{'type':'vector','data':[3,4,5,8,10]},[C])
    ma=task(F,'math-analysis',math);ck('math learned route and real stats',ma['plan']['kind']=='descriptive' and ma['packet']['data']['receipt']['result']['mean']==6)
    sw=seed(A,'software',{'type':'text','data':'Nexus specialist digest verification'},[B,C])
    so=task(A,'software-digest',sw);ck('software actual digest',so['packet']['data']['receipt']['result']['sha256']==__import__('hashlib').sha256(b'Nexus specialist digest verification').hexdigest())
    ck('no popularity as truth',ma['output'] is None and so['output'] is None)
    reject('analytical audience denied',lambda:task(A,'software-digest',sw,None,[B]))
    ck('isolated status',call(B,'chat','specialist-status',{'job':fx['job']}) is None)
    host=start();ck('durable status after restart',call(A,'chat','specialist-status',{'job':fx['job']})['receipt']==fx)
    ck('three completed tasks',len(host.completed())==3)
    # Wrong bytes must not load; a reserved task must not silently rerun.
    bad=out/'bad.npz';bad.write_bytes(b'not a model');reject('model tampering rejected',lambda:check_router(bad,router_sha));bad.unlink()
    args={'specialist':'living-fx','node':h['child'],'target':11000,'audience':[B,C,D]}
    j=fingerprint({'repo':A,'args':args,'model':router_sha})
    with closing(sqlite3.connect(host.jobs)) as c,c:c.execute("INSERT INTO runs VALUES(?,?,'reserved',NULL)",(j,A))
    reject('interrupted job not replayed',lambda:call(A,'specialist','specialist-run',args))
    ck('reservation remains',call(A,'chat','specialist-status',{'job':j})['state']=='reserved')
    ck('existing active model unchanged',sha_file(out/'router.npz')==router_sha and all(not r['activated_model'] for r in host.completed()))
    write_wav(out/'living-fx.wav',n.read(A,fx['output']))
    state=n.export();save(out/'pulse.json',state);save(out/'receipts.json',host.completed())
    brains={}
    for r in (A,F):
        ss=snapshot(root,project_id(r),out/'snapshots');name=project_id(r)+'.zip';shutil.copyfile(ss['path'],out/name);brains[r]={'file':name,'sha256':ss['sha256'],'anchor':ss['anchor']}
    ho={'anchor':fingerprint(state),'receipts_sha256':sha_file(out/'receipts.json'),'router_sha256':router_sha,'wav_sha256':sha_file(out/'living-fx.wav'),'brains':brains,'fx':fx['output'],'prior_anchor':h['anchor'],'reserved_job':j}
    save(out/'handoff.json',ho)
    e={'checks':checks,'passed':len(checks),'prior_events':len(record['events']),'events':len(state['events']),'specialists':3,'fx':v,'router_origin':'restored I40 active router' if router else 'new trained public fixture router','handoff':ho,'github_run':os.getenv('GITHUB_RUN_ID')}
    save(out/'evidence.json',e);print(json.dumps(e,indent=2))
def consume(folder,out):
    f=Path(folder);o=Path(out);o.mkdir(parents=True,exist_ok=False);h=load(f/'handoff.json')
    n=Network.restore(o/'pulse.sqlite',load(f/'pulse.json'),h['anchor'])
    model=check_router(f/'router.npz',h['router_sha256']);assert sha_file(f/'receipts.json')==h['receipts_sha256']
    bs={}
    for r,v in h['brains'].items():
        assert sha_file(f/v['file'])==v['sha256'];bs[r]=restore(f/v['file'],v['anchor'],o/'projects')
    rr=load(f/'receipts.json')
    for r in rr:
        old=n.read(r['repo'],r['input']);p=plan(model,r['specialist'],old,r['plan'].get('target'));assert p==r['plan']
        assert r['packet'] in bs[r['repo']].rows() and checked(r['packet']['data']['row'],r['packet']['data']['receipt'])
        if r['output']:assert n.read(r['repo'],r['output'])['parents']==[r['input']]
    write_wav(o/'living-fx.wav',n.read(A,h['fx']));assert sha_file(o/'living-fx.wav')==h['wav_sha256']==sha_file(f/'living-fx.wav')
    e={'restored':len(rr),'anchor':h['anchor'],'wav_sha256':h['wav_sha256'],'router_sha256':h['router_sha256'],'github_run':os.getenv('GITHUB_RUN_ID')}
    save(o/'evidence.json',e);print(json.dumps(e))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','consume']);p.add_argument('--folder',required=True);p.add_argument('--out',required=True);p.add_argument('--router');p.add_argument('--router-sha');a=p.parse_args()
    if a.action=='prepare':run(a.folder,a.out,a.router,a.router_sha)
    else:consume(a.folder,a.out)
