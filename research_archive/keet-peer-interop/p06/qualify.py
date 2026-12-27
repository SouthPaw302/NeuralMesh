import os,sys,tempfile,time,subprocess,statistics,json,sqlite3,copy,uuid
from pathlib import Path
from node import *
ROOT=Path(__file__).resolve().parent
def launch(root,name,source,key):
 ready=root/f'{name}.port';ready.unlink(missing_ok=True)
 p=subprocess.Popen([sys.executable,str(ROOT/'node.py'),'--source',source,'--target',name,'--db',str(root/f'{name}.db'),'--ready',str(ready)],env={**os.environ,'NEXUS_LOCAL_KEY':key.hex()}, stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
 for _ in range(200):
  if ready.exists():return p,int(ready.read_text())
  if p.poll() is not None:raise RuntimeError('failed to start')
  time.sleep(.01)
 p.terminate();p.wait();raise RuntimeError('startup timeout')
def stop(p):
 p.terminate();p.wait(timeout=5)
def count(db):
 with sqlite3.connect(db) as c:return c.execute('select count(*) from inbox').fetchone()[0]
def denied(port,key,env):
 try:send(port,key,env)
 except ValueError:return True
 return False
def qualify():
 with tempfile.TemporaryDirectory() as d:
  r=Path(d);key=os.urandom(32);a,b=None,None
  try:
   a,ap=launch(r,'A','B',key);b,bp=launch(r,'B','A',key)
   first=make(key,'A','B','ping');ack=send(bp,key,first);reverse=make(key,'B','A','pong');send(ap,key,reverse)
   checks={'distinct_processes':a.pid!=b.pid,'bidirectional':count(r/'A.db')==1 and count(r/'B.db')==1}
   t=copy.deepcopy(first);t['body']['text']='tampered';checks['tamper_rejected']=denied(bp,key,t)
   checks['wrong_key_rejected']=denied(bp,key,make(os.urandom(32),'A','B','bad'))
   checks['unapproved_route_rejected']=denied(bp,key,make(key,'C','B','bad'))
   checks['expired_rejected']=denied(bp,key,make(key,'A','B','old',now=int(time.time())-90))
   checks['duplicate_ack_and_journal']=send(bp,key,first)==ack and count(r/'B.db')==1
   conflicting=copy.deepcopy(first['body']);conflicting['text']='different';checks['id_conflict_rejected']=denied(bp,key,sign(key,conflicting))
   stop(b);b,bp=launch(r,'B','A',key)
   checks['restart_preserves_ack']=send(bp,key,first)==ack and count(r/'B.db')==1
   lat=[]
   for i in range(100):
    msg=make(key,'A','B',f'fixture {i}');t=time.perf_counter();send(bp,key,msg);lat.append((time.perf_counter()-t)*1000)
   checks['100_durable_receipts']=count(r/'B.db')==101
   assert all(checks.values()),checks
   return {'promoted':False,'scope':'loopback-only, no live Keet messages','checks':checks,'messages':100,'median_ms':statistics.median(lat),'p95_ms':sorted(lat)[94],'external_workers':0,'github_actions':0,'vercel_sandboxes':0}
  finally:
   for p in (a,b):
    if p and p.poll() is None:stop(p)
if __name__=='__main__':print(json.dumps(qualify(),indent=2))
