"""Nexus research-side authenticated gateway. Bind loopback; operator supplies TLS proxy."""
import argparse,base64,json,os,re,sys,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integration_71_80'))
from delivery_host import DeliveryHost
from orchestrator import strict,require,MAX
from transport import canonical
from specialists import CATALOG
class OperationalHost(DeliveryHost):
    wire={'wire-export':'federation-export','wire-enqueue':'delivery-enqueue','wire-claim':'delivery-claim','wire-receive':'delivery-receive','wire-ack':'delivery-ack'}
    operations=DeliveryHost.operations|{'capabilities','verified-addition'}|set(wire)
    def _run(self,b):
        op,r,a=b['op'],b['repo'],b['args']
        # Python packet canonical bytes may contain float forms such as 4.0.
        # Preserve them as opaque base64 rather than reserializing in JavaScript.
        if op in self.wire:
            target=self.wire[op];grant=self.policy['principals'][b['principal']][r]
            require(target in grant['ops'],'underlying operation denied')
            def pack(x):return base64.b64encode(canonical(x)).decode()
            def unpack(x):
                require(isinstance(x,str) and len(x)<=MAX,'wire bound')
                raw=base64.b64decode(x,validate=True);v=json.loads(raw)
                require(canonical(v)==raw,'noncanonical wire');return v
            if op in ('wire-enqueue','wire-receive'):
                strict(a,['wire']);args={'envelope':unpack(a['wire'])}
            elif op=='wire-ack':
                strict(a,['id','wire']);args={'id':a['id'],'ack':unpack(a['wire'])}
            else:args=a
            result=super()._run({**b,'op':target,'args':args})
            if op in ('wire-export','wire-receive'):return {'wire':pack(result)}
            if op=='wire-claim' and 'envelope' in result:
                return {**{k:v for k,v in result.items() if k!='envelope'},'wire':pack(result['envelope'])}
            return result
        if op=='capabilities':
            strict(a,[]);grant=self.policy['principals'][b['principal']][r]
            return {'repo':r,'role':b['role'],'operations':sorted(set(grant['ops'])&self.operations),
                    'specialists':list(self.registry.get(r,())) if b['role'] in ('specialist','swarm') and 'specialist-run' in grant['ops'] else [],
                    'delivery_enabled':self.delivery.config['enabled'],'openai_enabled':False}
        if op=='verified-addition':
            strict(a,['id','values']);v=a['values']
            require(isinstance(a['id'],str) and re.fullmatch('[0-9a-fA-F-]{36}-nexus-add',a['id']) is not None,'task id')
            require(isinstance(v,list) and len(v)==2 and all(type(x) is int and abs(x)<=9999999999 for x in v),'bounded integers')
            row={'id':a['id'],'kind':'arithmetic','description':'sum integers','payload':{'values':v}}
            p=self.brain(r).execute(row,role=b['role'])
            require(p['data']['receipt']['result']['sum']==sum(v),'reference disagreement')
            return {'sum':sum(v),'sha256':p['sha256']}
        return super()._run(b)
def from_config(path, host_class=OperationalHost):
    cfg=json.loads(Path(path).read_text())
    strict(cfg,['root','policy','pulse_policy','registry','router_path','router_sha','signing','trusted','delivery_config','delivery_db'])
    keys={};names=set()
    for principal in cfg['policy']['principals']:
        name='NEXUS_KEY_'+principal.upper().replace('-','_')
        require(re.fullmatch('[A-Z0-9_]+',name) and name not in names,'principal collision');names.add(name)
        if name in os.environ:
            k=bytes.fromhex(os.environ[name]);require(32<=len(k)<=64,'key length');keys[principal]=k
    require(len(set(keys.values()))==len(keys),'duplicate principal key')
    return host_class(cfg['root'],cfg['policy'],keys,cfg['pulse_policy'],cfg['registry'],cfg['router_path'],cfg['router_sha'],signing=cfg['signing'],trusted=cfg['trusted'],delivery_config=cfg['delivery_config'],delivery_db=cfg['delivery_db'])
def server(host,port=0):
    slots=threading.BoundedSemaphore(4)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,code,body):
            raw=canonical(body)
            if len(raw)>MAX:code,raw=413,b'{"error":"response too large; reconcile request"}'
            self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_POST(self):
            self.connection.settimeout(5)
            if self.path!='/v1/operation' or self.headers.get('Content-Type')!='application/json' or self.headers.get('Transfer-Encoding'):
                return self.reply(400,{'error':'invalid request'})
            try:n=int(self.headers.get('Content-Length','-1'))
            except ValueError:return self.reply(400,{'error':'invalid length'})
            if not 1<=n<=MAX:return self.reply(413,{'error':'invalid length'})
            if not slots.acquire(blocking=False):return self.reply(503,{'error':'busy'})
            try:
                raw=self.rfile.read(n)
                if len(raw)!=n:raise ValueError('incomplete')
                env=json.loads(raw);result=host.handle(env);self.reply(200,result)
            except (ValueError,KeyError,TypeError,PermissionError):self.reply(403,{'error':'operation rejected'})
            except Exception:self.reply(503,{'error':'operation unavailable; reconcile request'})
            finally:slots.release()
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--config',required=True);a.add_argument('--port',type=int,default=9180);q=a.parse_args()
    server(from_config(q.config),q.port).serve_forever()
