"""Signed federated transport of independently observed repository refs."""
import argparse,copy,json,os,re,secrets,shutil,time,urllib.request
from transport import *
from nexus import onboard
from lab_runtime import snapshot,restore,NeuralRouter,make_rows,TRAIN
from orchestrator import sign
DEST='southpaw302/neuralmesh'
PUBLIC=['southpaw302/godrender','southpaw302/earthobservatory']
def save(p,x):Path(p).write_bytes(canonical(x))
def load(p):return json.loads(Path(p).read_bytes())
def public_refs():
    # Only fixed approved public repos; no arbitrary network URL or token input.
    results=[]
    for r in [DEST]+PUBLIC:
        def get(s):
            q=urllib.request.Request('https://api.github.com/repos/'+r+s,headers={'Accept':'application/vnd.github+json','User-Agent':'Nexus-I70'})
            with urllib.request.urlopen(q,timeout=20) as h:return json.load(h)
        info=get('');need(info['private'] is False,'public runner refuses private repo')
        b=info['default_branch'];need(b=='main','unexpected default branch')
        f=get('/git/ref/heads/main');sha=f['object']['sha'];c=get('/git/commits/'+sha);need(c['sha']==sha,'commit mismatch')
        results.append({'repo':r,'branch':b,'sha':sha,'private':False})
    return results
def prepare(out,refs):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);source=out/'source';source.mkdir()
    records={x['repo']:x for x in refs};need(DEST in records and 2<=len(records)<=4,'repo set')
    for r,x in records.items():
        need(r==repo_id(r) and re.fullmatch('[0-9a-f]{40}',x['sha']) and type(x['private']) is bool,'ref')
        onboard(source,r,commit=x['sha'])
    origins=sorted(set(records)-{DEST});grants=[[r,DEST] for r in origins]
    hand={'refs':refs,'grants':grants,'transfers':[],'observation':'live GitHub API' if os.getenv('GITHUB_RUN_ID') else 'operator connector verified refs'}
    for i,r in enumerate(origins):
        b=open_project(source,project_id(r));row={'id':'ref-'+records[r]['sha'],'kind':'digest','description':'verify repository branch reference digest','payload':{'text':canonical(records[r]).decode()}}
        packet=b.execute(row,role='specialist');priv,pub=keygen(out/('key-'+str(i)))
        envelope=export(source,r,DEST,[packet['sha256']],priv,pub,grants)
        ep=out/('transfer-'+str(i)+'.json');pp=out/('public-'+str(i)+'.pem');save(ep,envelope);shutil.copyfile(pub,pp)
        hand['transfers'].append({'origin':r,'file':ep.name,'sha256':sha_file(ep),'public':pp.name,'public_sha256':sha_file(pp),'packet':packet['sha256']})
    save(out/'handoff.json',hand)
    print(fingerprint(hand))
def consume(folder,out,anchor):
    f=Path(folder);out=Path(out);out.mkdir(parents=True,exist_ok=False);h=load(f/'handoff.json');need(fingerprint(h)==anchor,'handoff pin')
    root=out/'projects';root.mkdir();refs={x['repo']:x for x in h['refs']};onboard(root,DEST,commit=refs[DEST]['sha'])
    for r in refs:
        if r!=DEST:onboard(root,r,commit=refs[r]['sha'])
    trusted={t['origin']:(f/t['public'],t['public_sha256']) for t in h['transfers']}
    checks=[];receipts=[]
    def ck(n,v):assert v,n;checks.append(n)
    def reject(n,fn):
        try:fn()
        except (ValueError,PermissionError,KeyError,TypeError):checks.append(n);return
        raise AssertionError(n)
    # Authenticated destination host, including original Pulse and specialist operations.
    router=NeuralRouter();router.fit(make_rows(TRAIN,'i70-host',1));router.save(out/'router.npz')
    p={'projects':sorted(refs),'exchange':h['grants'],'panel':sorted(refs)[:2]}
    key=secrets.token_bytes(32);policy={'principals':{'receiver':{DEST:{'roles':['chat','specialist'],'ops':['federation-import','status','federation-read']}}},'exchange':h['grants'],'bridge':{}}
    host=FederationHost(root,policy,{'receiver':key},p,{},out/'router.npz',sha_file(out/'router.npz'),signing={},trusted=trusted)
    def call(role,env):
        t=int(time.time());req={'v':1,'principal':'receiver','nonce':secrets.token_hex(16),'issued':t,'expires':t+60,'repo':DEST,'role':role,'op':'federation-import','args':{'envelope':env}}
        return host.handle(sign(req,key))['result']
    for t in h['transfers']:
        ck('transport bytes '+t['origin'],sha_file(f/t['file'])==t['sha256'])
        e=load(f/t['file']);bad=copy.deepcopy(e);bad['body']['packets'][0]['data']['row']['description']='tampered'
        reject('tamper rejected '+t['origin'],lambda:call('specialist',bad))
        reject('chat cannot import '+t['origin'],lambda:call('chat',e))
        reject('wrong destination '+t['origin'],lambda:verify(e,t['origin'],h['grants'],trusted))
        reject('unknown trust '+t['origin'],lambda:verify(e,DEST,h['grants'],{}))
        reject('expired transfer '+t['origin'],lambda:verify(e,DEST,h['grants'],trusted,now=e['body']['expires']))
        result=call('specialist',e);ck('signed import '+t['origin'],result['receipt']['inserted']==1 and not result['duplicate'])
        again=call('specialist',e);ck('idempotent transfer '+t['origin'],again['duplicate'] and again['receipt']==result['receipt'])
        receipts.append(result['receipt'])
    # Authenticated Node adapter invokes the same persistent Python host; no public HTTP endpoint.
    import subprocess,sys
    t=h['transfers'][0];now=int(time.time())
    body={'v':1,'principal':'receiver','nonce':secrets.token_hex(16),'issued':now,'expires':now+60,'repo':DEST,'role':'chat','op':'federation-read','args':{'origin':t['origin'],'sha256':[t['packet']]}}
    cfg={'root':str(root.resolve()),'policy':policy,'pulse_policy':p,'registry':{},'router_path':str((out/'router.npz').resolve()),'router_sha':sha_file(out/'router.npz'),'signing':{},'trusted':{r:[str(Path(v[0]).resolve()),v[1]] for r,v in trusted.items()}}
    config=out/'host-config.json';save(config,cfg)
    env={**os.environ,'NEXUS_FEDERATION_ENABLED':'1','NEXUS_FEDERATION_CONFIG':str(config.resolve()),'NEXUS_KEY_RECEIVER':key.hex(),'NEXUS_PYTHON':sys.executable}
    js="import {invokeFederation} from "+json.dumps((HERE/'host-adapter.mjs').as_uri())+";let s='';for await(const x of process.stdin)s+=x;console.log(JSON.stringify(await invokeFederation(JSON.parse(s))));"
    readback=json.loads(subprocess.check_output(['node','--input-type=module','-e',js],input=canonical(sign(body,key)),env=env,timeout=50))
    ck('real Node host scoped read',readback['result'][0]['sha256']==t['packet'])
    config.unlink()
    b=open_project(root,project_id(DEST));packets=b.rows();ck('all distinct source packets persisted',len(packets)==len(h['transfers']))
    ck('imported packets not project owned',b.export()['data']['packets']==[])
    ck('destination manifest unchanged',b.allowed==frozenset())
    ss=snapshot(root,b.project,out/'snapshots');shutil.copyfile(ss['path'],out/'brain.zip')
    restored=restore(out/'brain.zip',ss['anchor'],out/'restored');ck('brain restored imported receipts',restored.rows()==packets)
    # Replay after restoring destination brain: inbox state is part of snapshot, no duplicate operation.
    t=h['transfers'][0];dup=ingest(out/'restored',DEST,load(f/t['file']),h['grants'],trusted)
    ck('durable inbox restored',dup['duplicate'])
    result={'passed':len(checks),'checks':checks,'received':len(packets),'source_repos':sorted(t['origin'] for t in h['transfers']),'receipts':receipts,'brain_anchor':ss['anchor'],'brain_sha256':ss['sha256'],'handoff_anchor':anchor,'observation':h['observation'],'github_run':os.getenv('GITHUB_RUN_ID')}
    save(out/'evidence.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','consume']);p.add_argument('--out',required=True);p.add_argument('--refs');p.add_argument('--folder');p.add_argument('--anchor');a=p.parse_args()
    if a.action=='prepare':prepare(a.out,load(a.refs) if a.refs else public_refs())
    else:consume(a.folder,a.out,a.anchor)
