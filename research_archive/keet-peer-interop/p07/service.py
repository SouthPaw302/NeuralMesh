"""Persistent Nexus service bridge, native local qualification. No runner launch."""
import argparse,hashlib,hmac,json,os,re,sqlite3,time,threading,uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from p04_bridge import canon,digest,mac,key_from_env
import p06_node
SCHEMA="NEXUS/MESSAGE-SERVICE/1"
ALIAS="approved-peer"
MAX=8192
def signed(k,b):return {'body':b,'mac':mac(k,b)}
def verify(k,e):
 if not isinstance(e,dict) or set(e)!={'body','mac'} or not isinstance(e['body'],dict) or not isinstance(e['mac'],str) or not hmac.compare_digest(mac(k,e['body']),e['mac']):raise ValueError('signature')
 return e['body']
def request(k,op,*,text=None,target=None,cursor=0,now=None):
 now=int(time.time()) if now is None else now
 b={'schema':SCHEMA,'id':uuid.uuid4().hex,'op':op,'created':now,'expires':now+90,'peer':ALIAS}
 if op=='submit':b['text']=text
 elif op=='status':b['target']=target
 elif op=='receive':b['cursor']=cursor
 return signed(k,b)
def validate(k,e):
 b=verify(k,e); common={'schema','id','op','created','expires','peer'}
 fields={'submit':{'text'},'status':{'target'},'receive':{'cursor'}}
 if b.get('op') not in fields or set(b)!=common|fields[b['op']] or b['schema']!=SCHEMA or b['peer']!=ALIAS or not isinstance(b['id'],str) or not re.fullmatch('[a-f0-9]{32}',b['id']):raise ValueError('operation')
 now=int(time.time())
 if type(b['created']) is not int or type(b['expires']) is not int or not 0<b['expires']-b['created']<=90 or b['created']>now+5 or b['expires']<now:raise ValueError('expired')
 if b['op']=='submit' and (not isinstance(b['text'],str) or not 0<len(b['text'].encode())<=2048):raise ValueError('text')
 if b['op']=='status' and (not isinstance(b['target'],str) or not re.fullmatch('[a-f0-9]{32}',b['target'])):raise ValueError('target')
 if b['op']=='receive' and (type(b['cursor']) is not int or b['cursor']<0):raise ValueError('cursor')
 return b
def response(k,b,result):
 return signed(k,{'schema':SCHEMA,'id':b['id'],'request_sha256':digest(b),'result':result})
def verify_response(k,e,r):
 b=verify(k,r)
 if set(b)!={'schema','id','request_sha256','result'} or b['schema']!=SCHEMA or b['id']!=e['body']['id'] or b['request_sha256']!=digest(e['body']):raise ValueError('binding')
 return b['result']
class Store:
 def __init__(self,db):
  self.db=db
  with self.connect() as c:
   c.executescript('CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY,hash TEXT NOT NULL,body TEXT NOT NULL,state TEXT NOT NULL,detail TEXT); CREATE TABLE IF NOT EXISTS inbox(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_id TEXT UNIQUE,body TEXT NOT NULL);')
   c.execute("UPDATE outbox SET state='indeterminate',detail='interrupted; reconcile; never auto-resend' WHERE state='sending'")
 def connect(self):return sqlite3.connect(self.db,timeout=5)
 def submit(self,b):
  with self.connect() as c:
   c.execute('BEGIN IMMEDIATE')
   old=c.execute('SELECT hash,state FROM outbox WHERE id=?',(b['id'],)).fetchone()
   if old:
    if old[0]!=digest(b):raise ValueError('id conflict')
    return {'message_id':b['id'],'state':old[1]}
   c.execute('INSERT INTO outbox VALUES(?,?,?,\'queued\',NULL)',(b['id'],digest(b),canon(b).decode()))
  return {'message_id':b['id'],'state':'queued'}
 def status(self,id):
  with self.connect() as c:r=c.execute('SELECT state,detail FROM outbox WHERE id=?',(id,)).fetchone()
  return {'message_id':id,'state':r[0] if r else 'unknown','detail':r[1] if r else None}
 def claim(self):
  with self.connect() as c:
   c.execute('BEGIN IMMEDIATE')
   r=c.execute("SELECT id,body FROM outbox WHERE state='queued' ORDER BY rowid LIMIT 1").fetchone()
   if not r:return None
   b=json.loads(r[1]);now=int(time.time())
   if b['expires']<now:
    c.execute("UPDATE outbox SET state='expired' WHERE id=?",(r[0],));return None
   c.execute("UPDATE outbox SET state='sending' WHERE id=?",(r[0],));return b
 def finish(self,id,state,detail):
  if state not in ('fixture_received','transport_submitted','indeterminate'):raise ValueError('state')
  with self.connect() as c:
   if c.execute("UPDATE outbox SET state=?,detail=? WHERE id=? AND state='sending'",(state,detail,id)).rowcount!=1:raise ValueError('claim')
 def ingest(self,event):
  # Only the trusted transport adapter calls this, not the HTTP listener.
  if set(event)!={'id','text','source'} or event['source']!=ALIAS or not isinstance(event['text'],str) or len(event['text'].encode())>2048:raise ValueError('event')
  with self.connect() as c:c.execute('INSERT OR IGNORE INTO inbox(event_id,body) VALUES(?,?)',(event['id'],canon(event).decode()))
 def receive(self,cursor):
  with self.connect() as c:rows=c.execute('SELECT seq,body FROM inbox WHERE seq>? ORDER BY seq LIMIT 20',(cursor,)).fetchall()
  return {'cursor':rows[-1][0] if rows else cursor,'events':[json.loads(x[1]) for x in rows]}
class LocalFixtureAdapter:
 """Use P06 on 127.0.0.1 only. Never represents actual Keet delivery."""
 def __init__(self,peer_port,inbound_db,k):self.peer_port=peer_port;self.inbound_db=inbound_db;self.k=k
 def send(self,b):
  now=int(time.time())
  m=p06_node.sign(self.k,{'schema':p06_node.SCHEMA,'id':b['id'],'source':'service','destination':'peer','kind':'text','created':now,'expires':now+60,'text':b['text']})
  r=p06_node.send(self.peer_port,self.k,m)
  return 'fixture_received', digest(r)
 def poll(self):
  if not Path(self.inbound_db).is_file():return []
  # The P06 listener verifies each peer envelope before inserting it.
  try:
   with sqlite3.connect(self.inbound_db) as c:rows=c.execute('SELECT id,body FROM inbox ORDER BY rowid').fetchall()
  except sqlite3.OperationalError:return []
  return [{'id':i,'text':json.loads(b)['text'],'source':ALIAS} for i,b in rows if json.loads(b)['source']=='peer' and json.loads(b)['destination']=='service']
def dispatch(store,adapter,stopped):
 while not stopped.is_set():
  b=store.claim()
  if b:
   try:state,detail=adapter.send(b);store.finish(b['id'],state,detail)
   except Exception:store.finish(b['id'],'indeterminate','transport outcome unknown; no automatic resend')
  try:
   for event in adapter.poll():store.ingest(event)
  except Exception:
   # Continue read-only polling later; never automatically retry a claimed send.
   pass
  stopped.wait(.05)
def serve(store,adapter,key,ready):
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass # no user text or auth material in logs
  def do_POST(self):
   try:
    if self.path!='/v1/message':raise ValueError('path')
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<=MAX:raise ValueError('length')
    self.connection.settimeout(3);b=validate(key,json.loads(self.rfile.read(size)))
    if b['op']=='submit':res=store.submit(b)
    elif b['op']=='status':res=store.status(b['target'])
    else:res=store.receive(b['cursor'])
    v=response(key,b,res);code=200
   except (ValueError,KeyError,TypeError,TimeoutError):v={'error':'rejected'};code=400
   raw=canon(v);self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 stopped=threading.Event();t=threading.Thread(target=dispatch,args=(store,adapter,stopped),daemon=True);t.start()
 try:
  with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
   Path(ready).write_text(str(server.server_address[1]));server.serve_forever(.1)
 finally:stopped.set();t.join(5)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--db',required=True);p.add_argument('--ready',required=True);p.add_argument('--fixture-peer-port',type=int,required=True);p.add_argument('--fixture-inbox',required=True);a=p.parse_args();os.umask(0o077)
 k=key_from_env();transport=bytes.fromhex(os.environ['NEXUS_LOCAL_KEY'])
 if len(transport)!=32:raise ValueError('transport key')
 serve(Store(a.db),LocalFixtureAdapter(a.fixture_peer_port,a.fixture_inbox,transport),k,a.ready)
