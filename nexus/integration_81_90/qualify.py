"""Cross-process end-to-end integration qualification, synthetic non-production projects."""
import argparse,json,os,secrets,subprocess,threading,time
from gateway import *
from transport import keygen
from nexus import onboard
from lab_runtime import NeuralRouter,make_rows,TRAIN,sha_file
def run(out):
    start=time.monotonic();out=Path(out);out.mkdir(parents=True,exist_ok=False)
    root=out/'projects';root.mkdir();A='fixture/possiblyengine';B='fixture/neuralmesh'
    for r in (A,B):onboard(root,r,commit='1'*40)
    signing={r:keygen(out/('key-'+r.split('/')[1])) for r in (A,B)}
    trust={r:(str(v[1]),sha_file(v[1])) for r,v in signing.items()}
    keys={p:secrets.token_bytes(32) for p in ('chat','specialist','swarm')}
    grants=[[A,B]]
    policy={'principals':{
        'chat':{B:{'roles':['chat'],'ops':['capabilities','verified-addition','pulse','federation-read']}},
        'specialist':{A:{'roles':['specialist'],'ops':['capabilities','verified-addition','submit','work','status','pulse','specialist-run','federation-export','delivery-enqueue','delivery-claim','delivery-ack','delivery-status','wire-export','wire-enqueue','wire-claim','wire-ack']}},
        'swarm':{B:{'roles':['swarm'],'ops':['capabilities','verified-addition','delivery-receive','wire-receive']}}
    },'exchange':grants,'bridge':{}}
    p={'projects':[A,B],'exchange':grants,'panel':[A,B]}
    router=NeuralRouter();router.fit(make_rows(TRAIN,'i90-fixture',1));router.save(out/'router.npz')
    cfg={'revision':1,'grants':grants,'keys':{r:{'public':str(v[1].resolve()),'sha256':sha_file(v[1]),'state':'active'} for r,v in signing.items()},'max_attempts':2,'lease_seconds':15,'enabled':True}
    server_config={'root':str(root.resolve()),'policy':policy,'pulse_policy':p,'registry':{A:['math-analysis']},'router_path':str((out/'router.npz').resolve()),'router_sha':sha_file(out/'router.npz'),'signing':{r:[str(x.resolve()) for x in v] for r,v in signing.items()},'trusted':trust,'delivery_config':cfg,'delivery_db':str(out/'outbox.sqlite')}
    f=out/'host-config.json';f.write_bytes(canonical(server_config))
    for k,v in keys.items():os.environ['NEXUS_KEY_'+k.upper()]=v.hex()
    h=from_config(f);s=server(h);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    try:
        env={**os.environ,'NEXUS_TEST_FIXTURE':json.dumps({'endpoint':f'http://127.0.0.1:{s.server_port}/v1/operation','origin':A,'dest':B,'keys':{r:k.hex() for r,k in keys.items()}})}
        raw=subprocess.check_output(['node',str(HERE/'client-proof.mjs')],env=env,timeout=90)
        result=json.loads(raw);result['seconds']=round(time.monotonic()-start,3);result['prior_host_inherited']=True;result['github_run']=os.getenv('GITHUB_RUN_ID')
        (out/'evidence.json').write_bytes(canonical(result));print(json.dumps(result,indent=2))
    finally:s.shutdown();s.server_close()
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--out',required=True);run(a.parse_args().out)
