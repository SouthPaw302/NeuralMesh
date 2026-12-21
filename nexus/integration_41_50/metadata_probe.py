"""Host-local exchange of operator-observed repository refs; no remote writes."""
import argparse,json,re,secrets,os
from pathlib import Path
from network import Network,fingerprint,canonical
from nexus import onboard
from host import PulseHost
from orchestrator import sign
def run(refs,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);root=out/'projects'
    repos=['southpaw302/libertydj','southpaw302/godrender','southpaw302/neuralmesh']
    by={r['repo']:r for r in refs}
    assert set(by)==set(repos) and len(refs)==3
    for repo in repos:
        r=by[repo];assert set(r)=={'repo','sha','branch'} and re.fullmatch('[0-9a-f]{40}',r['sha']) and isinstance(r['branch'],str) and len(r['branch'])<=100
        onboard(root,repo,commit=r['sha'])
    a,b,c=repos
    exchange=[[a,b],[a,c],[b,c]]
    p={'projects':repos,'exchange':exchange,'panel':[b,c]}
    key=secrets.token_bytes(32);policy={'principals':{'operator':{r:{'roles':['specialist','chat'],'ops':['pulse']} for r in repos}},'exchange':exchange,'bridge':{}}
    h=PulseHost(root,policy,{'operator':key},p,clock=lambda:1000)
    def call(repo,role,action,body):
        return h.handle(sign({'v':1,'principal':'operator','nonce':secrets.token_hex(16),'issued':999,'expires':1050,'repo':repo,'role':role,'op':'pulse','args':{'action':action,'body':body}},key))['result']
    call(c,'chat','subscribe',{'domain':'software'})
    k=call(a,'specialist','publish',{'domain':'software','parents':[],'audience':[b,c],'artifact':{'type':'text','data':canonical(by[a]).decode()},'op':None})
    m=call(b,'specialist','remix',{'parents':[k],'op':{'name':'append','value':'\n'+canonical(by[b]).decode()},'audience':[c]})
    assert call(c,'chat','feed',{})==[k,m]
    n=call(c,'chat','read',{'node':m})
    assert [json.loads(x) for x in n['artifact']['data'].splitlines()]==[by[a],by[b]]
    state=h.network.export();anchor=fingerprint(state)
    (out/'pulse.json').write_bytes(canonical(state))
    restored=Network.restore(out/'restored.sqlite',state,anchor)
    assert restored.read(c,m)==n
    e={'scope':'Actual connector-observed branch refs; authorized local proof, not live repo agent activity. No votes or remote mutation. Ref observations supplied by operator, not independently queried by module.','refs':refs,'seed':k,'remix':m,'received_by':c,'anchor':anchor,'events':len(state['events']),'restored':True}
    (out/'evidence.json').write_bytes(canonical(e));print(json.dumps(e,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--refs',required=True);p.add_argument('--out',required=True);q=p.parse_args();run(json.loads(Path(q.refs).read_text()),q.out)
