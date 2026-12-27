"""Nexus local message plane, loopback-only. Not a Keet-compatible DHT node."""
import argparse,hashlib,hmac,json,os,re,socket,socketserver,sqlite3,time,uuid
from pathlib import Path
SCHEMA="NEXUS/LOCAL-MSG/1"
MAX=8192
def canonical(o):return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def digest(o):return hashlib.sha256(canonical(o)).hexdigest()
def sign(key,b):return {"body":b,"mac":hmac.new(key,canonical(b),hashlib.sha256).hexdigest()}
def verify(key,env):
 if not isinstance(env,dict) or set(env)!={'body','mac'} or not isinstance(env['body'],dict) or not isinstance(env['mac'],str) or not hmac.compare_digest(sign(key,env['body'])['mac'],env['mac']):raise ValueError("authentication")
 return env['body']
def make(key,source,destination,text,now=None):
 now=int(time.time()) if now is None else now
 return sign(key,{'schema':SCHEMA,'id':uuid.uuid4().hex,'source':source,'destination':destination,'kind':'text','created':now,'expires':now+60,'text':text})
def validate(b,source,target,now=None):
 if set(b)!={'schema','id','source','destination','kind','created','expires','text'} or b['schema']!=SCHEMA or b['source']!=source or b['destination']!=target or b['kind']!='text':raise ValueError("route")
 if not isinstance(b['id'],str) or not re.fullmatch('[0-9a-f]{32}',b['id']):raise ValueError("id")
 if not isinstance(b['text'],str) or not 0<len(b['text'].encode())<=2048:raise ValueError("payload")
 now=int(time.time()) if now is None else now
 if type(b['created']) is not int or type(b['expires']) is not int or not 0<b['expires']-b['created']<=60 or b['expires']<now or b['created']>now+5:raise ValueError("expiry")
def accept(db,key,env,source,target):
 b=verify(key,env);validate(b,source,target);d=digest(b)
 with sqlite3.connect(db,timeout=3) as c:
  c.execute('CREATE TABLE IF NOT EXISTS inbox(id TEXT PRIMARY KEY, hash TEXT NOT NULL, body TEXT NOT NULL, receipt TEXT NOT NULL)')
  c.execute('BEGIN IMMEDIATE')
  old=c.execute('SELECT hash,receipt FROM inbox WHERE id=?',(b['id'],)).fetchone()
  if old:
   if old[0]!=d:raise ValueError("conflict")
   return json.loads(old[1])
  receipt=sign(key,{'schema':SCHEMA,'id':b['id'],'sha256':d,'recipient':target,'state':'durably_received'})
  c.execute('INSERT INTO inbox VALUES(?,?,?,?)',(b['id'],d,canonical(b).decode(),canonical(receipt).decode()))
  return receipt
def send(port,key,env):
 # No external network routing. Destination is fixed by the controller.
 with socket.create_connection(('127.0.0.1',port),timeout=3) as sock:
  sock.sendall(canonical(env)+b'\n'); f=sock.makefile('rb'); raw=f.readline(MAX+1)
 if not raw or len(raw)>MAX:raise ValueError('response size')
 r=json.loads(raw)
 if 'error' in r:raise ValueError('rejected')
 b=verify(key,r);m=env['body']
 if b!={'schema':SCHEMA,'id':m['id'],'sha256':digest(m),'recipient':m['destination'],'state':'durably_received'}:raise ValueError('receipt binding')
 return r
def start(port,key,db,source,target,ready):
 class Handler(socketserver.StreamRequestHandler):
  def handle(self):
   self.connection.settimeout(3)
   try:
    raw=self.rfile.readline(MAX+1)
    if len(raw)>MAX or not raw.endswith(b'\n'):raise ValueError("frame")
    r=accept(db,key,json.loads(raw),source,target)
   except (ValueError,TypeError,KeyError,UnicodeError,TimeoutError):r={'error':'rejected'}
   self.wfile.write(canonical(r)+b'\n')
 class Server(socketserver.TCPServer):allow_reuse_address=True
 with Server(('127.0.0.1',port),Handler) as s:
  Path(ready).write_text(str(s.server_address[1]));s.serve_forever(.1)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=0);p.add_argument('--db',required=True);p.add_argument('--source',required=True);p.add_argument('--target',required=True);p.add_argument('--ready',required=True);a=p.parse_args()
 os.umask(0o077)
 key=bytes.fromhex(os.environ['NEXUS_LOCAL_KEY'])
 if len(key)!=32:raise ValueError('key length')
 start(a.port,key,a.db,a.source,a.target,a.ready)
