"""Pull-only CPU worker using the existing authenticated Nexus operation gateway.

No command execution, no automatic dispatch, no public inbound port on worker.
Typed results independently verified; language results explicitly unverified.
"""
import argparse,hashlib,json,os,secrets,sqlite3,sys,time,urllib.request,urllib.parse
from pathlib import Path
from contextlib import closing
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integration_81_90'))
from gateway import OperationalHost,server,from_config
from orchestrator import strict,require,sign,MAX
from transport import canonical
from engine import checked,receipt_for
from federation import row_validate
from lab_runtime import caps
OPS={'cpu-submit','cpu-claim','cpu-complete','cpu-status'}
MODELS={'typed-v1','qwen35-4b','lfm3-1.7b'}
def valid_id(s):return isinstance(s,str) and len(s)==32 and all(c in '0123456789abcdef' for c in s)
def validate_job(job):
 if not isinstance(job,dict) or job.get('model') not in MODELS:raise ValueError('model denied')
 if job['model']=='typed-v1':
  strict(job,['model','row']);row_validate(job['row'])
 else:
  strict(job,['model','prompt','max_tokens'])
  require(isinstance(job['prompt'],str) and 1<=len(job['prompt'])<=6000,'prompt bound')
  require(type(job['max_tokens']) is int and 1<=job['max_tokens']<=256,'token bound')
 require(len(canonical(job))<=32_000,'job bound')
class CPUHost(OperationalHost):
 operations=OperationalHost.operations|OPS
 def __init__(self,*a,**kw):
  super().__init__(*a,**kw);self.cpu_db=self.root/'cpu-worker.sqlite'
  with closing(self.db()) as c,c:
   c.execute('CREATE TABLE IF NOT EXISTS cpu_jobs (repo TEXT,id TEXT,owner TEXT,job TEXT,state TEXT,worker TEXT,lease TEXT,expiry INTEGER,result TEXT,PRIMARY KEY(repo,id))')
 def db(self):return sqlite3.connect(self.cpu_db,timeout=10)
 def _run(self,b):
  op,r,p,a=b['op'],b['repo'],b['principal'],b['args']
  if op not in OPS:return super()._run(b)
  require(b['role']==('specialist' if op in ('cpu-claim','cpu-complete') else 'chat'),'CPU role denied')
  self.brain(r) # reuse onboarded project boundary
  now=int(self.clock())
  with closing(self.db()) as c,c:
   c.execute('BEGIN IMMEDIATE')
   # Do not silently retry expired jobs. New submission requires an explicit new ID.
   c.execute("UPDATE cpu_jobs SET state='expired' WHERE state='leased' AND expiry<=?",(now,))
   if op=='cpu-submit':
    strict(a,['id','job']);require(valid_id(a['id']),'job id');validate_job(a['job'])
    require(c.execute("SELECT COUNT(*) FROM cpu_jobs WHERE repo=? AND state IN ('queued','leased')",(r,)).fetchone()[0]<32,'queue full')
    c.execute("INSERT INTO cpu_jobs VALUES(?,?,?,?,'queued',NULL,NULL,NULL,NULL)",(r,a['id'],p,canonical(a['job']).decode()))
    return {'id':a['id'],'state':'queued'}
   if op=='cpu-claim':
    strict(a,['models']);m=a['models'];require(isinstance(m,list) and 1<=len(m)<=3 and len(set(m))==len(m) and set(m)<=MODELS,'model capabilities')
    require(not c.execute("SELECT 1 FROM cpu_jobs WHERE worker=? AND state='leased'",(p,)).fetchone(),'worker busy')
    for jid,raw in c.execute("SELECT id,job FROM cpu_jobs WHERE repo=? AND state='queued' ORDER BY rowid",(r,)):
     job=json.loads(raw)
     if job['model'] not in m:continue
     lease=secrets.token_hex(16);c.execute("UPDATE cpu_jobs SET state='leased',worker=?,lease=?,expiry=? WHERE repo=? AND id=?",(p,lease,now+1800,r,jid))
     return {'id':jid,'job':job,'lease':lease,'expiry':now+1800}
    return {'state':'empty'}
   require(valid_id(a.get('id')),'job id')
   row=c.execute('SELECT owner,job,state,worker,lease,expiry,result FROM cpu_jobs WHERE repo=? AND id=?',(r,a['id'])).fetchone();require(row is not None,'unknown job')
   owner,raw,state,worker,lease,expiry,result=row;job=json.loads(raw)
   if op=='cpu-status':
    strict(a,['id']);require(p==owner,'job owner denied');return {'id':a['id'],'state':state,'result':json.loads(result) if result else None}
   strict(a,['id','lease','result']);require(state=='leased' and p==worker and isinstance(a['lease'],str) and secrets.compare_digest(a['lease'],lease) and expiry>now,'lease denied')
   res=a['result']
   if job['model']=='typed-v1':
    strict(res,['receipt']);require(checked(job['row'],res['receipt']),'typed verification failed')
    decision={'status':'verified','receipt':res['receipt']}
   else:
    strict(res,['answer','model_sha256','elapsed_ms'])
    require(isinstance(res['answer'],str) and 1<=len(res['answer'])<=16000,'language output bound')
    require(isinstance(res['model_sha256'],str) and len(res['model_sha256'])==64 and all(x in '0123456789abcdef' for x in res['model_sha256']),'model hash')
    require(type(res['elapsed_ms']) is int and 0<=res['elapsed_ms']<=1800000,'elapsed bound')
    decision={'status':'unverified-language','output':res}
   require(len(canonical(decision))<64_000,'receipt bound')
   c.execute("UPDATE cpu_jobs SET state='done',result=? WHERE repo=? AND id=?",(canonical(decision).decode(),r,a['id']));return {'id':a['id'],'state':'done','verification':decision['status']}
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kw):raise ValueError('redirect denied')
HTTP=urllib.request.build_opener(NoRedirect(),urllib.request.ProxyHandler({}))
def endpoint(url):
 u=urllib.parse.urlparse(url)
 require(not u.username and not u.password and not u.query and not u.fragment and u.path=='/v1/operation' and (u.scheme=='https' and u.hostname or u.scheme=='http' and u.hostname in ('127.0.0.1','localhost','::1')),'HTTPS or local endpoint required');return url
def call(url,key,principal,repo,role,op,args):
 now=int(time.time());b={'v':1,'principal':principal,'nonce':secrets.token_hex(16),'issued':now,'expires':now+90,'repo':repo,'role':role,'op':op,'args':args}
 req=urllib.request.Request(endpoint(url),data=canonical(sign(b,key)),headers={'Content-Type':'application/json'})
 with HTTP.open(req,timeout=30) as resp:raw=resp.read(MAX+1)
 require(len(raw)<=MAX,'response bound');d=json.loads(raw);require(d['request']==b['nonce'] and d['repo']==repo and d['op']==op,'response mismatch');return d['result']
def worker_once(url,key,principal,repo,models=None):
 models=models or {};job=call(url,key,principal,repo,'specialist','cpu-claim',{'models':['typed-v1',*models]})
 if job.get('state')=='empty':return job
 validate_job(job['job']);task=job['job'];t=time.monotonic()
 if task['model']=='typed-v1':result={'receipt':receipt_for(task['row'])}
 else:
  cfg=models[task['model']];strict(cfg,['endpoint','sha256']);u=urllib.parse.urlparse(cfg['endpoint'])
  require(u.scheme=='http' and u.hostname=='127.0.0.1' and not u.username and not u.password and u.path=='/v1/chat/completions' and not u.query and not u.fragment,'local model endpoint only')
  payload={'model':task['model'],'messages':[{'role':'user','content':task['prompt']}],'max_tokens':task['max_tokens'],'temperature':0}
  with HTTP.open(urllib.request.Request(cfg['endpoint'],data=canonical(payload),headers={'Content-Type':'application/json'}),timeout=1200) as r:raw=r.read(MAX+1)
  require(len(raw)<=MAX,'model response bound');answer=json.loads(raw)['choices'][0]['message']['content']
  result={'answer':answer,'model_sha256':cfg['sha256'],'elapsed_ms':round((time.monotonic()-t)*1000)}
 return call(url,key,principal,repo,'specialist','cpu-complete',{'id':job['id'],'lease':job['lease'],'result':result})
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['server','worker']);p.add_argument('--config');p.add_argument('--port',type=int,default=9180);p.add_argument('--endpoint');p.add_argument('--repo');p.add_argument('--principal');p.add_argument('--models');a=p.parse_args()
 if a.mode=='server':server(from_config(a.config,host_class=CPUHost),a.port).serve_forever()
 else:
  key=bytes.fromhex(os.environ['NEXUS_CPU_KEY']);require(len(key)>=32,'key strength')
  print(json.dumps(worker_once(a.endpoint,key,a.principal,a.repo,json.loads(Path(a.models).read_text()) if a.models else {})))
if __name__=='__main__':main()
