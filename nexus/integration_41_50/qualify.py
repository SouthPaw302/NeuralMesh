"""Actual PCM transformations and verified computation; fixture identities and votes."""
import argparse, json, math, os, time, sys, wave, hashlib, copy
from network import *
from nexus import onboard
from lab_runtime import snapshot,restore,sha_file
A='fixture/libertydj';B='fixture/godrender';C='fixture/neuralmesh';D='fixture/oringo';E='fixture/private';F='fixture/possiblyengine'
P={'projects':[A,B,C,D,E,F],'exchange':[[A,B],[A,C],[A,D],[B,A],[B,C],[B,D],[F,C]],'panel':[C,D]}
def save(p,v):Path(p).write_bytes(canonical(v))
def load(p):return json.loads(Path(p).read_bytes())
def prepare(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);root=out/'projects';t=time.perf_counter()
    for r in P['projects']:onboard(root,r)
    n=Network(root/'pulse.sqlite',P);checks=[]
    def ck(k,v):assert v,k;checks.append(k)
    def reject(k,f):
        try:f()
        except (ValueError,PermissionError,KeyError,TypeError,FileExistsError):checks.append(k);return
        raise AssertionError(k)
    def seed(r,d,a,aud):
        return n.append(r,'publish',{'domain':d,'parents':[],'audience':sorted(aud),'artifact':a,'op':None})
    for r in (A,B,C,D,E):n.append(r,'subscribe',{'domain':'music'})
    reject('duplicate subscription',lambda:n.append(A,'subscribe',{'domain':'music'}))
    samples=[round(9000*math.sin(2*math.pi*220*i/8000)+3000*math.sin(2*math.pi*330*i/8000)) for i in range(8000)]
    art={'type':'vector','data':samples}
    reject('ungranted audience',lambda:seed(A,'music',art,[E]))
    k=seed(A,'music',art,[B,C,D])
    ck('seed received in subscribed feed',n.feed(B)==[k])
    ck('private project isolated',n.feed(E)==[])
    reject('unauthorized read',lambda:n.read(E,k))
    reject('duplicate seed',lambda:seed(A,'music',art,[B,C,D]))
    reject('invalid transform evidence',lambda:n.append(B,'publish',{'domain':'music','parents':[k],'audience':[C,D],'artifact':art,'op':{'name':'gain','value':60}}))
    reject('missing ancestor',lambda:n.remix(B,['1'*64],{'name':'reverse','value':None},[C,D]))
    reject('ungranted remix audience',lambda:n.remix(B,[k],{'name':'reverse','value':None},[E]))
    # A restricted derivative cannot be sent to a new recipient even if the remixer has a grant.
    restricted=seed(A,'music',{'type':'vector','data':[1,2,3]},[B])
    reject('onward disclosure blocked despite grant',lambda:n.remix(B,[restricted],{'name':'reverse','value':None},[C]))
    x=n.remix(B,[k],{'name':'gain','value':60},[A,C,D])
    y=n.remix(B,[k],{'name':'reverse','value':None},[A,C,D])
    ck('different actual artifact hashes',n.read(C,x)['lineage']['data']['artifact_sha']!=n.read(C,y)['lineage']['data']['artifact_sha'])
    ck('real gain attenuates peak',n.read(A,x)['metric']['peak']<n.read(A,k)['metric']['peak'])
    ck('reverse preserves energy',n.read(A,y)['metric']['sum_squares']==n.read(A,k)['metric']['sum_squares'])
    ck('lineage parents recorded',n.read(A,y)['parents']==[k] and n.read(A,y)['depth']==1)
    ck('both variants received',x in n.feed(C) and y in n.feed(C))
    ck('pending no votes',n.consensus(A,[x,y])['status']=='pending')
    def vote(r,node,score):return n.append(r,'vote',{'node':node,'score':score,'criterion':'preference','observation':'scripted fixture preference'})
    reject('owner cannot vote',lambda:vote(B,x,100))
    reject('private reviewer cannot vote',lambda:vote(E,x,100))
    vote(C,x,80);vote(C,y,65)
    reject('reviewer replay blocked',lambda:vote(C,x,100))
    ck('incomplete independent panel cannot choose',n.consensus(A,[x,y])['winner'] is None)
    vote(D,x,90);vote(D,y,70)
    decision=n.consensus(A,[x,y]);ck('complete panel selects actual variant',decision['winner']==x and decision['score_totals'][x]==170 and not decision['activated'])
    # Feedback returns to origin for next generation, explicitly host-triggered.
    child=n.remix(A,[decision['winner']],{'name':'gain','value':110},[B,C,D])
    ck('second generation contains winning parent',n.read(B,child)['parents']==[x] and n.read(B,child)['depth']==2)
    blend=n.remix(A,[x,y],{'name':'blend','value':50},[B,C,D])
    ck('two-parent blend exact first sample',n.read(B,blend)['artifact']['data'][0]==(n.read(A,x)['artifact']['data'][0]+n.read(A,y)['artifact']['data'][0])//2)
    reject('non-sibling comparison',lambda:n.consensus(A,[child,x]))
    # Software and mathematics use typed outputs, not arbitrary code execution.
    sw=seed(A,'software',{'type':'text','data':'alpha'},[B,C])
    sw2=n.remix(B,[sw],{'name':'append','value':' beta'},[A,C])
    ck('cross-project text artifact transformed',n.read(C,sw2)['artifact']['data']=='alpha beta')
    mathk=seed(F,'math',{'type':'vector','data':[3,4,5]},[C])
    reject('scientific/math popularity not truth',lambda:vote(C,mathk,100))
    reject('cross-domain parents',lambda:n.remix(A,[x,sw2],{'name':'blend','value':50},[C]))
    reject('no implicit subscription for math',lambda:n.append(C,'subscribe',{'domain':'unknown'}))
    ck('math is not in music feed',mathk not in n.feed(C))
    n.append(C,'subscribe',{'domain':'math'});ck('separate domain subscription',mathk in n.feed(C))
    reject('metric write by other project',lambda:n.metric_to_brain(C,child,root))
    result=n.metric_to_brain(A,child,root);again=n.metric_to_brain(A,child,root)
    ck('actual deterministic evidence persisted once',result==again and inspect(root,A)['experiences']==1 and result['data']['receipt']['result']['passed'])
    ck('other brain not modified',inspect(root,B)['experiences']==0)
    n=Network(root/'pulse.sqlite',P);ck('restart retains consensus',n.consensus(A,[x,y])==decision)
    reject('policy changes require epoch',lambda:Network(root/'pulse.sqlite',{**P,'exchange':[]}))
    # Actual signed I21 host request, scoped to each repository and role.
    from host import PulseHost
    from orchestrator import sign
    import secrets
    keys={'fixture-host':secrets.token_bytes(32)}
    hp={'principals':{'fixture-host':{A:{'roles':['chat','specialist'],'ops':['pulse']},E:{'roles':['chat'],'ops':['pulse']}}},'exchange':P['exchange'],'bridge':{}}
    host=PulseHost(root,hp,keys,P,clock=lambda:1000)
    def request(repo,role,action,body):
        return sign({'v':1,'principal':'fixture-host','nonce':secrets.token_hex(16),'issued':999,'expires':1050,'repo':repo,'role':role,'op':'pulse','args':{'action':action,'body':body}},keys['fixture-host'])
    req=request(A,'chat','subscribe',{'domain':'software'})
    ck('signed host subscription',host.handle(req)['result']=='software')
    reject('host nonce replay',lambda:host.handle(req))
    reject('chat cannot publish pulse',lambda:host.handle(request(A,'chat','publish',{})))
    reject('signed other repo denied',lambda:host.handle(request(B,'specialist','feed',{})))
    obj={'domain':'software','parents':[],'audience':[B,C],'artifact':{'type':'text','data':'signed specialist seed'},'op':None}
    signed_id=host.handle(request(A,'specialist','publish',obj))['result']
    ck('signed specialist publishes',host.handle(request(A,'chat','read',{'node':signed_id}))['result']['artifact']['data']=='signed specialist seed')
    reject('signed private repo denied read',lambda:host.handle(request(E,'chat','read',{'node':signed_id})))
    reject('pulse policy cannot extend I25 grants',lambda:PulseHost(root,{**hp,'exchange':[]},keys,P))
    rec=n.export();anchor=fingerprint(rec);save(out/'pulse.json',rec)
    bad=copy.deepcopy(rec);bad['events'][0]['body']['domain']='math'
    reject('tampered checkpoint anchor',lambda:Network.restore(out/'bad.sqlite',bad,anchor))
    reject('tampered journal even with recomputed outer hash',lambda:Network.restore(out/'bad.sqlite',bad,fingerprint(bad)))
    for name,k0 in [('seed',k),('winner',x),('generation2',child),('blend',blend)]:
        p=out/(name+'.wav');write_wav(p,n.read(A,k0))
        with wave.open(str(p),'rb') as w:ck('actual PCM '+name,w.getnframes()==8000 and w.getframerate()==8000 and w.getsampwidth()==2)
    ss=snapshot(root,project_id(A),out/'snapshots')
    import shutil
    shutil.copyfile(ss['path'],out/'brain.zip')
    h={'anchor':anchor,'brain_anchor':ss['anchor'],'brain_sha256':ss['sha256'],'winner':x,'seed':k,'child':child,'variants':[x,y],'blend':blend,'metric_packet':result['sha256'],'events':len(rec['events']),'nodes':len(n.state()['nodes']),'wav_sha256':{p.name:sha_file(p) for p in out.glob('*.wav')}}
    save(out/'handoff.json',h)
    e={'passed':len(checks),'checks':checks,'handoff':h,'score':decision,'before_peak':n.read(A,k)['metric']['peak'],'winner_peak':n.read(A,x)['metric']['peak'],'child_peak':n.read(A,child)['metric']['peak'],'seconds':time.perf_counter()-t,'scope':'actual PCM and reference computations; fixture project identities and scripted votes','github_run':os.getenv('GITHUB_RUN_ID')}
    save(out/'evidence.json',e);print(json.dumps(e,indent=2))
def consume(folder,out):
    folder=Path(folder);out=Path(out);out.mkdir(parents=True,exist_ok=False);h=load(folder/'handoff.json')
    n=Network.restore(out/'pulse.sqlite',load(folder/'pulse.json'),h['anchor'])
    assert len(n.export()['events'])==h['events'] and len(n.state()['nodes'])==h['nodes']
    decision=n.consensus(A,h['variants']);assert decision['winner']==h['winner']
    assert n.read(A,h['child'])['parents']==[h['winner']]
    assert sha_file(folder/'brain.zip')==h['brain_sha256']
    b=restore(folder/'brain.zip',h['brain_anchor'],out/'projects')
    assert len(b.rows())==1 and b.rows()[0]['sha256']==h['metric_packet']
    for name,k in [('seed',h['seed']),('winner',h['winner']),('generation2',h['child']),('blend',h['blend'])]:
        p=out/(name+'.wav');write_wav(p,n.read(A,k));assert sha_file(p)==h['wav_sha256'][p.name] and sha_file(folder/p.name)==h['wav_sha256'][p.name]
    e={'anchor':h['anchor'],'events':h['events'],'nodes':h['nodes'],'decision':decision,'metric_packet':h['metric_packet'],'wav_reproduced':4,'github_run':os.getenv('GITHUB_RUN_ID')}
    save(out/'evidence.json',e);print(json.dumps(e,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','consume']);p.add_argument('--out',required=True);p.add_argument('--folder');a=p.parse_args()
    if a.action=='prepare':prepare(a.out)
    else:consume(a.folder,a.out)
