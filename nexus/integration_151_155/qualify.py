"""Native Nexus gateway + existing NeuralMesh owner endpoint on real loopback HTTP."""
import os,sys,tempfile,threading,subprocess,secrets,shutil,json,urllib.error
from pathlib import Path
from research_host import ResearchHost,research_state
from cpu_bridge import from_config,server,call
from transport import keygen
from nexus import onboard
from lab_runtime import NeuralRouter,sha_file,canonical,open_project
def run(state,release,out):
    repo='southpaw302/neuralmesh';other='fixture/other'
    with tempfile.TemporaryDirectory() as td:
        d=Path(td);root=d/'projects';root.mkdir()
        shutil.copytree(Path(state)/'nexus-model-vault',root/'nexus-model-vault')
        for r in [repo,other]:onboard(root,r,commit='a5fc44aa1441cf82878b731a4d88debd69e15ed8')
        keys={p:secrets.token_bytes(32) for p in ('chat','other','specialist')}
        signing={r:keygen(d/('key-'+r.split('/')[1])) for r in [repo,other]};trust={r:(str(v[1]),sha_file(v[1])) for r,v in signing.items()}
        policy={'principals':{'chat':{repo:{'roles':['chat'],'ops':['research-status','capabilities']}},'other':{other:{'roles':['chat'],'ops':['research-status']}},'specialist':{repo:{'roles':['specialist'],'ops':['research-status']}}},'exchange':[],'bridge':{}}
        router=NeuralRouter();router.save(d/'router.npz')
        cfg={'revision':1,'grants':[],'keys':{r:{'public':str(v[1].resolve()),'sha256':sha_file(v[1]),'state':'active'} for r,v in signing.items()},'max_attempts':2,'lease_seconds':15,'enabled':False}
        config={'root':str(root),'policy':policy,'pulse_policy':{'projects':[repo,other],'exchange':[],'panel':[repo,other]},'registry':{},'router_path':str(d/'router.npz'),'router_sha':sha_file(d/'router.npz'),'signing':{r:[str(x) for x in v] for r,v in signing.items()},'trusted':trust,'delivery_config':cfg,'delivery_db':str(d/'outbox.sqlite')}
        f=d/'host.json';f.write_bytes(canonical(config))
        for k,v in keys.items():os.environ['NEXUS_KEY_'+k.upper()]=v.hex()
        os.environ['NEXUS_RESEARCH_VAULT_PROJECT']='nexus-model-vault'
        host=from_config(f,host_class=ResearchHost);s=server(host);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{s.server_port}/v1/operation'
        checks=[]
        def req(p,r,role='chat',op='research-status',args=None,key=None):return call(url,key or keys[p],p,r,role,op,args or {})
        def ok(name,x):assert x,name;checks.append(name)
        def deny(name,fn):
            try:fn()
            except (urllib.error.HTTPError,ValueError,PermissionError):checks.append(name);return
            raise AssertionError(name)
        try:
            v=req('chat',repo);ok('actual vault model via native signed gateway',v['model_count']==1 and v['models'][0]['integrity'])
            ok('other repository sees only own state',req('other',other)['model_count']==0)
            deny('cross-project denied',lambda:req('other',repo))
            deny('specialist not owner read role',lambda:req('specialist',repo,'specialist'))
            deny('invalid key',lambda:req('chat',repo,key=b'0'*32))
            deny('caller vault override denied',lambda:req('chat',repo,args={'vault':'nexus-model-vault'}))
            ok('existing gateway capabilities',req('chat',repo,op='capabilities')['repo']==repo)
            deny('ungranted training action',lambda:req('chat',repo,op='train'))
            proc=subprocess.run(['node','--test','cloud/nexus-status.test.mjs','embedded/nexus-client.test.mjs'],cwd=release,env={**os.environ,'NEXUS_PROOF_ENDPOINT':url,'NEXUS_PROOF_KEY':keys['chat'].hex()},capture_output=True,text=True,timeout=45)
            if proc.returncode:raise RuntimeError(proc.stdout+proc.stderr)
            report={'native_gateway_checks':checks,'node_test_output':proc.stdout,'actual_native_vault':v,'scope':'loopback real Nexus host and NeuralMesh API module; no live deployed host or production credentials','main_merge':False}
            out.write_text(json.dumps(report,indent=2));print(json.dumps(report))
        finally:s.shutdown();s.server_close();os.environ.pop('NEXUS_RESEARCH_VAULT_PROJECT',None)
if __name__=='__main__':run(sys.argv[1],sys.argv[2],Path(sys.argv[3]))
