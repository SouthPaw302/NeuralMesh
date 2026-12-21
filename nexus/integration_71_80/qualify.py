"""Public synthetic fixture qualification. Private project state is never uploaded."""
import argparse,copy,json,os,secrets,time,concurrent.futures
from delivery import *
from transport import keygen,export,open_project,project_id
from nexus import onboard
from lab_runtime import snapshot,restore,NeuralRouter,make_rows,TRAIN
from delivery_host import DeliveryHost
from orchestrator import sign
O='fixture/godrender';D='fixture/neuralmesh';X='fixture/libertydj'
def run(out):
    start=time.monotonic();out=Path(out);out.mkdir(parents=True,exist_ok=False)
    root=out/'projects';root.mkdir()
    for r in (O,D,X):onboard(root,r,commit='1'*40)
    origin=open_project(root,project_id(O));row={'id':'i80-job','kind':'digest','description':'verify delivery fixture','payload':{'text':'Nexus I80 durable transport'}}
    p=origin.execute(row,role='specialist')
    keys={r:keygen(out/('key-'+r.split('/')[1])) for r in (O,D,X)}
    def record(pub,state='active'):return {'public':str(pub.resolve()),'sha256':sha_file(pub),'state':state}
    cfg={'revision':1,'grants':[[O,D]],'keys':{r:record(v[1]) for r,v in keys.items()},'max_attempts':2,'lease_seconds':10,'enabled':True}
    clock=[int(time.time())];now=lambda:clock[0]
    db=out/'outbox.sqlite';d=Delivery(db,cfg,clock=now);checks=[]
    def ck(n,v):assert v,n;checks.append(n)
    def reject(n,fn):
        try:fn()
        except (ValueError,PermissionError,KeyError,TypeError):checks.append(n);return
        raise AssertionError(n)
    def envelope(private=None,public=None):
        return export(root,O,D,[p['sha256']],private or keys[O][0],public or keys[O][1],cfg['grants'],now=now())
    e=envelope();q=d.enqueue(O,e);ck('content-addressed enqueue',q==fingerprint(e) and d.enqueue(O,e)==q)
    reject('wrong origin',lambda:d.enqueue(X,e))
    reject('unscoped status',lambda:d.state(X,q))
    bad=copy.deepcopy(e);bad['body']['destination']=X
    reject('ungranted destination',lambda:d.enqueue(O,bad))
    bad=copy.deepcopy(e);bad['signature']='A'*88
    reject('corrupt signature',lambda:d.enqueue(O,bad))
    def race():
        try:return Delivery(db,cfg,clock=now).claim(O,q)
        except ValueError:return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:claims=list(ex.map(lambda _:race(),range(6)))
    winners=[c for c in claims if c];ck('six concurrent claimers one lease',len(winners)==1)
    leased=winners[0]
    reject('lease mismatch',lambda:d.release(O,q,'wrong'))
    reject('wrong recipient signing key',lambda:d.receive(root,D,e,keys[X][0]))
    ck('bad recipient key has no side effect',len(open_project(root,project_id(D)).rows())==0)
    ack=d.receive(root,D,e,keys[D][0])
    ck('verified import exactly one row',len(open_project(root,project_id(D)).rows())==1)
    # Lost ack: do not acknowledge; recreate sender process and reclaim after timeout.
    clock[0]+=11;d=Delivery(db,cfg,clock=now);again=d.claim(O,q)
    ck('restart reclaimed identical signed bytes',again['envelope']==e and again['lease']!=leased['lease'])
    reject('stale lease release',lambda:d.release(O,q,leased['lease']))
    ack2=d.receive(root,D,e,keys[D][0]);ck('duplicate returns same receipt',ack2['body']['receipt']==ack['body']['receipt'])
    forged=copy.deepcopy(ack2);forged['body']['receipt']['transfer']='0'*64
    reject('ack transfer substitution',lambda:d.acknowledge(O,q,forged))
    forged=copy.deepcopy(ack2);forged['signature']='A'*88
    reject('ack signature invalid',lambda:d.acknowledge(O,q,forged))
    ck('signed ack accepted',not d.acknowledge(O,q,ack2)['duplicate'])
    ck('ack replay idempotent',d.acknowledge(O,q,ack)['duplicate'])
    ck('sender knows confirmed state',d.state(O,q)['state']=='acked')
    reject('acked job cannot claim',lambda:d.claim(O,q))
    q2=d.enqueue(O,envelope());l=d.claim(O,q2);d.release(O,q2,l['lease'])
    l=d.claim(O,q2);d.release(O,q2,l['lease'])
    ck('attempt bound',d.claim(O,q2)['state']=='exhausted')
    qe=d.enqueue(O,envelope());clock[0]+=601
    ck('expired job not sent',d.claim(O,qe)['state']=='exhausted')
    old=copy.deepcopy(cfg);new=copy.deepcopy(cfg);new['revision']=2
    new['keys'][O]['state']='revoked';dv=Delivery(db,new,clock=now)
    reject('revocation blocks old sender',lambda:dv.enqueue(O,envelope()))
    reject('stale live instance',lambda:d.enqueue(O,envelope()))
    reject('policy rollback denied',lambda:Delivery(db,old,clock=now))
    nextkey=keygen(out/'rotated');new['revision']=3;new['keys'][O]=record(nextkey[1]);dv=Delivery(db,new,clock=now)
    reject('old key cannot enqueue after rotation',lambda:dv.enqueue(O,envelope()))
    rot=envelope(*nextkey);qr=dv.enqueue(O,rot)
    ck('rotated key accepted',dv.claim(O,qr)['state']=='leased')
    ar=dv.receive(root,D,rot,keys[D][0]);ck('new transfer same packet not duplicated',ar['body']['receipt']['inserted']==0)
    dv.acknowledge(O,qr,ar)
    off=copy.deepcopy(new);off['revision']=4;off['enabled']=False;dv=Delivery(db,off,clock=now)
    reject('kill switch',lambda:dv.enqueue(O,rot))
    ck('disabled read status',dv.state(O,qr)['state']=='acked')
    # Restore ledger + I70 destination brain independently; operator must reconcile
    # both backups and host nonce ledger before any production dispatch.
    ledger=out/'ledger-backup.sqlite';sha=dv.backup(ledger);ck('consistent ledger backup',sha_file(ledger)==sha)
    restored=Delivery(ledger,off,clock=now);ck('restored acknowledgement',restored.state(O,qr)['state']=='acked')
    b=open_project(root,project_id(D));ss=snapshot(root,b.project,out/'snapshots')
    rb=restore(ss['path'],ss['anchor'],out/'restore')
    ck('I70 brain restored unchanged',rb.rows()==b.rows() and len(rb.rows())==1)
    # Host role check against same durable delivery store, no new host stack.
    on=copy.deepcopy(off);on['revision']=5;on['enabled']=True
    router=NeuralRouter();router.fit(make_rows(TRAIN,'i80-host',1));router.save(out/'router.npz')
    hkey=secrets.token_bytes(32);ops=['delivery-status','delivery-enqueue','delivery-claim','delivery-receive','delivery-ack']
    pol={'principals':{'op':{O:{'roles':['chat','specialist'],'ops':ops},D:{'roles':['specialist'],'ops':ops}}},'exchange':cfg['grants'],'bridge':{}}
    host=DeliveryHost(root,pol,{'op':hkey},{'projects':[O,D],'exchange':cfg['grants'],'panel':[O,D]}, {},out/'router.npz',sha_file(out/'router.npz'),signing={O:nextkey,D:keys[D]},trusted={},delivery_config=on,delivery_db=db,clock=now)
    def call(repo,role,op,args):
        body={'v':1,'principal':'op','nonce':secrets.token_hex(16),'issued':now(),'expires':now()+60,'repo':repo,'role':role,'op':op,'args':args}
        return host.handle(sign(body,hkey))['result']
    ck('signed host status',call(O,'chat','delivery-status',{'id':qr})['state']=='acked')
    reject('chat cannot enqueue',lambda:call(O,'chat','delivery-enqueue',{'envelope':rot}))
    reject('host cannot expand grant',lambda:DeliveryHost(root,pol,{'op':hkey},{'projects':[O,D],'exchange':cfg['grants'],'panel':[O,D]}, {},out/'router.npz',sha_file(out/'router.npz'),signing={},trusted={},delivery_config={**on,'grants':[[D,O]]},delivery_db=db,clock=now))
    e3=envelope(*nextkey);qid=call(O,'specialist','delivery-enqueue',{'envelope':e3})['id']
    c=call(O,'specialist','delivery-claim',{'id':qid})
    a=call(D,'specialist','delivery-receive',{'envelope':c['envelope']})
    ck('signed host complete delivery',not call(O,'specialist','delivery-ack',{'id':qid,'ack':a})['duplicate'])
    ck('host duplicate packet still one row',len(open_project(root,project_id(D)).rows())==1)
    result={'passed':len(checks),'checks':checks,'seconds':round(time.monotonic()-start,3),'race_claimers':6,'race_winners':1,'retry_attempts':2,'destination_rows':1,'backup_sha256':sha,'brain_anchor':ss['anchor'],'github_run':os.getenv('GITHUB_RUN_ID'),'scope':'synthetic digest fixture, actual Ed25519, SQLite, host authentication'}
    (out/'evidence.json').write_bytes(canonical(result));print(json.dumps(result,indent=2))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--out',required=True);run(a.parse_args().out)
