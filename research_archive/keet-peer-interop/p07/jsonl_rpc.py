"""Single-owner stdio RPC for a reviewed Keet daemon; fixed command surface.
The caller/host supplies the trusted already-launched process. No auto-join or installation.
"""
import json,os,selectors,subprocess,time,uuid
class DaemonRPC:
 def __init__(self,process,timeout=25):
  self.process=process;self.timeout=timeout;self.buf=b'';self.select=selectors.DefaultSelector()
  if not process.stdin or not process.stdout:raise ValueError('stdio pipes required')
  self.select.register(process.stdout,selectors.EVENT_READ)
 def __call__(self,cmd,args):
  if cmd not in ('current','send','messages'):raise ValueError('command denied')
  rid=uuid.uuid4().hex
  req=json.dumps({'id':rid,'cmd':cmd,'args':args},separators=(',',':')).encode()+b'\n'
  if len(req)>8192:raise ValueError('frame limit')
  self.process.stdin.write(req);self.process.stdin.flush()
  end=time.monotonic()+self.timeout
  while time.monotonic()<end:
   while b'\n' in self.buf:
    line,self.buf=self.buf.split(b'\n',1)
    try:event=json.loads(line)
    except Exception:continue
    if isinstance(event,dict) and event.get('id')==rid:return event
   if len(self.buf)>262144:raise RuntimeError('oversized reply')
   wait=end-time.monotonic()
   if wait<=0 or not self.select.select(wait):break
   data=os.read(self.process.stdout.fileno(),16384)
   if not data:raise RuntimeError('daemon closed')
   self.buf+=data
  raise TimeoutError('daemon response unknown; do not retry outbound')
 def close(self):
  self.select.close()
