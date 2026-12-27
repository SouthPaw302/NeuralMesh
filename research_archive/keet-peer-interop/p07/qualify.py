import tempfile,subprocess,sys,os,sqlite3,time,json,urllib.request,urllib.error,copy
from pathlib import Path
from service import *
import p06_node
B=Path(__file__).resolve().parent
def launch(path,argv,env,ready):
 ready.unlink(missing_ok=True)
 p=subprocess.Popen([sys.executable,str(B/path),*map(str,argv)],env={**os.environ,**env},stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
 for _ in range(200):
  if ready.exists():return p,int(ready.read_text())
  if p.poll() is not None:raise RuntimeError('process exited')
  time.sleep(.01)
 p.terminate();p.wait();raise RuntimeError('startup')
def stop(p):
 if p and p.poll() is None:p.terminate();p.wait(timeout=5)
def call(port,k,req):
 h=urllib.request.Request(f'http://127.0.0.1:{port}/v1/message',data=canon(req),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(h,timeout=3) as r:return verify_response(k,req,json.loads(r.read()))
def reject(port,k,req):
 try:call(port,k,req)
 except urllib.error.HTTPError as e:return e.code==400
 return False
def until(fn,check):
 for _ in range(100):
  v=fn()
  if check(v):return v
  time.sleep(.05)
 raise RuntimeError('deadline')
def qualify():
 with tempfile.TemporaryDirectory() as d:
  r=Path(d); k=os.urandom(32); t=os.urandom(32); transport={'NEXUS_LOCAL_KEY':t.hex()}; env={**transport,'NEXUS_BRIDGE_KEY':k.hex()}
  peer,receiver,svc=None,None,None
  try:
   peer,pp=launch('p06_node.py',['--db',r/'peer.db','--source','service','--target','peer','--ready',r/'peer.ready'],transport,r/'peer.ready')
   receiver,rp=launch('p06_node.py',['--db',r/'incoming.db','--source','peer','--target','service','--ready',r/'in.ready'],transport,r/'in.ready')
   def start():return launch('service.py',['--db',r/'service.db','--ready',r/'svc.ready','--fixture-peer-port',pp,'--fixture-inbox',r/'incoming.db'],env,r/'svc.ready')
   svc,port=start();checks={};req=request(k,'submit',text='controlled fixture message');mid=req['body']['id']
   q=call(port,k,req);checks['queue_admission']=q['state']=='queued'
   state=lambda:call(port,k,request(k,'status',target=mid))
   v=until(state,lambda v:v['state']=='fixture_received')
   checks['transport_ack']=v['state']=='fixture_received'
   checks['duplicate_submit_no_resend']=call(port,k,req)['state']=='fixture_received'
   with sqlite3.connect(r/'peer.db') as c:checks['exactly_one_peer_entry']=c.execute('select count(*) from inbox').fetchone()[0]==1
   conflict=copy.deepcopy(req['body']);conflict['text']='different';checks['conflict_rejected']=reject(port,k,signed(k,conflict))
   bad=copy.deepcopy(req['body']);bad['peer']='other';checks['peer_scope']=reject(port,k,signed(k,bad))
   checks['wrong_key']=reject(port,k,request(os.urandom(32),'submit',text='unauthorized'))
   checks['expired']=reject(port,k,request(k,'submit',text='old',now=int(time.time())-100))
   p06_node.send(rp,t,p06_node.make(t,'peer','service','fixture response from peer'))
   result=until(lambda:call(port,k,request(k,'receive',cursor=0)),lambda v:len(v['events'])==1)
   checks['inbound_listener']=result['events'][0]['text']=='fixture response from peer'
   checks['cursor']=call(port,k,request(k,'receive',cursor=result['cursor']))['events']==[]
   stop(svc);svc,port=start();checks['restart_receipt']=state()['state']=='fixture_received'
   checks['restart_inbox']=call(port,k,request(k,'receive',cursor=0))==result
   # Simulate crash while dispatch was claimed; restart must fail closed.
   stop(svc);pending=request(k,'submit',text='interrupted fixture')['body']
   s=Store(r/'service.db');s.submit(pending);assert s.claim()['id']==pending['id']
   svc,port=start();checks['interrupted_no_auto_resend']=call(port,k,request(k,'status',target=pending['id']))['state']=='indeterminate'
   with sqlite3.connect(r/'peer.db') as c:checks['single_send_after_restart']=c.execute('select count(*) from inbox').fetchone()[0]==1
   assert all(checks.values()),checks
   return {'promoted':False,'checks':checks,'transport':'actual separate native P06 peer; HTTP listener loopback only','actual_keet_messages':0,'external_workers':0,'github_actions':0,'vercel_sandboxes':0}
  finally:
   for p in [svc,receiver,peer]:stop(p)
if __name__=='__main__':print(json.dumps(qualify(),indent=2))
