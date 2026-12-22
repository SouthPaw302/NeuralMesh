"""Real loopback HTTP and subprocess CPU worker, no production credentials."""
import json,os,secrets,subprocess,sys,tempfile,threading,time,urllib.error
from pathlib import Path
from cpu_bridge import *
from transport import keygen
from nexus import onboard
from lab_runtime import NeuralRouter,make_rows,TRAIN,sha_file
def run():
 with tempfile.TemporaryDirectory() as td:
  out=Path(td);root=out/'projects';root.mkdir();A='fixture/neuralmesh';B='fixture/godrender'
  for r in [A,B]:onboard(root,r,commit='1'*40)
  signing={r:keygen(out/('key-'+r.split('/')[1])) for r in [A,B]};trust={r:(str(v[1]),sha_file(v[1])) for r,v in signing.items()}
  keys={p:secrets.token_bytes(32) for p in ['chat','worker','other']}
  policy={'principals':{'chat':{A:{'roles':['chat'],'ops':['cpu-submit','cpu-status','capabilities']}},'worker':{A:{'roles':['specialist'],'ops':['cpu-claim','cpu-complete']}},'other':{B:{'roles':['specialist'],'ops':['cpu-claim','cpu-complete']}}},'exchange':[],'bridge':{}}
  router=NeuralRouter();router.save(out/'router.npz')
  cfg={'revision':1,'grants':[],'keys':{r:{'public':str(v[1].resolve()),'sha256':sha_file(v[1]),'state':'active'} for r,v in signing.items()},'max_attempts':2,'lease_seconds':15,'enabled':False}
  config={'root':str(root),'policy':policy,'pulse_policy':{'projects':[A,B],'exchange':[],'panel':[A,B]},'registry':{},'router_path':str(out/'router.npz'),'router_sha':sha_file(out/'router.npz'),'signing':{r:[str(x) for x in v] for r,v in signing.items()},'trusted':trust,'delivery_config':cfg,'delivery_db':str(out/'outbox.sqlite')}
  f=out/'host.json';f.write_bytes(canonical(config))
  for k,v in keys.items():os.environ['NEXUS_KEY_'+k.upper()]=v.hex()
  host=from_config(f,host_class=CPUHost);s=server(host);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{s.server_port}/v1/operation'
  checks=[]
  def req(p,op,args,repo=A,role=None,key=None):
   return call(url,key or keys[p],p,repo,role or ('chat' if p=='chat' else 'specialist'),op,args)
  def ok(name,x):assert x,name;checks.append(name)
  def denied(name,fn):
   try:fn()
   except (urllib.error.HTTPError,PermissionError,ValueError):checks.append(name);return
   raise AssertionError(name)
  try:
   row=make_rows({'arithmetic':['sum integers']},'pc-fixture',432)[0];job={'model':'typed-v1','row':row};id=secrets.token_hex(16)
   ok('existing capability route',req('chat','capabilities',{})['repo']==A)
   ok('queue',req('chat','cpu-submit',{'id':id,'job':job})['state']=='queued')
   denied('wrong key',lambda:req('worker','cpu-claim',{'models':['typed-v1']},key=b'0'*32))
   denied('cross project',lambda:req('other','cpu-claim',{'models':['typed-v1']}))
   denied('chat cannot claim',lambda:req('chat','cpu-claim',{'models':['typed-v1']}))
   denied('arbitrary command refused',lambda:req('chat','cpu-submit',{'id':secrets.token_hex(16),'job':{'model':'shell','command':'ls'}}))
   ok('unsupported model mismatch',req('worker','cpu-claim',{'models':['qwen35-4b']})['state']=='empty')
   raw=subprocess.check_output([sys.executable,str(HERE/'cpu_bridge.py'),'worker','--endpoint',url,'--repo',A,'--principal','worker'],env={**os.environ,'NEXUS_CPU_KEY':keys['worker'].hex()},timeout=30);d=json.loads(raw);ok('separate worker process',d['verification']=='verified')
   status=req('chat','cpu-status',{'id':id});ok('verified end-to-end receipt',status['state']=='done' and checked(row,status['result']['receipt']))
   denied('worker cannot inspect owner status',lambda:req('worker','cpu-status',{'id':id}))
   id2=secrets.token_hex(16);req('chat','cpu-submit',{'id':id2,'job':job});lease=req('worker','cpu-claim',{'models':['typed-v1']})
   denied('wrong lease',lambda:req('worker','cpu-complete',{'id':id2,'lease':'0'*32,'result':{'receipt':receipt_for(row)}}))
   bad=receipt_for(row);bad['result']['sum']+=1
   denied('forged computation',lambda:req('worker','cpu-complete',{'id':id2,'lease':lease['lease'],'result':{'receipt':bad}}))
   denied('one active lease per worker',lambda:req('worker','cpu-claim',{'models':['typed-v1']}))
   req('worker','cpu-complete',{'id':id2,'lease':lease['lease'],'result':{'receipt':receipt_for(row)}})
   denied('duplicate completion',lambda:req('worker','cpu-complete',{'id':id2,'lease':lease['lease'],'result':{'receipt':receipt_for(row)}}))
   id3=secrets.token_hex(16);req('chat','cpu-submit',{'id':id3,'job':{'model':'qwen35-4b','prompt':'test fixture','max_tokens':8}});l=req('worker','cpu-claim',{'models':['qwen35-4b']})
   result=req('worker','cpu-complete',{'id':id3,'lease':l['lease'],'result':{'answer':'fixture only, not inference','model_sha256':'a'*64,'elapsed_ms':1}})
   ok('language result not marked verified',result['verification']=='unverified-language')
   denied('non-TLS remote endpoint',lambda:endpoint('http://192.0.2.1/v1/operation'))
   return {'checks':checks,'passed':len(checks),'transport':'loopback HTTP, existing signed gateway','real_cpu_worker':True,'language_path':'synthetic completion only','external_pc_connected':False,'production_credentials':False,'resources':caps(root)}
  finally:s.shutdown();s.server_close()
if __name__=='__main__':print(json.dumps(run(),indent=2))
