"""Private file-only mailbox for the P07 service. No code execution from requests."""
import argparse, json, os, re, stat, sys, time, urllib.request, urllib.error
from pathlib import Path
P07=Path(__file__).resolve().parent.parent/'p07'
if not P07.exists():P07=Path(__file__).resolve().parent.parent/'keet-p07'
sys.path.insert(0,str(P07))
from p04_bridge import canon,key_from_env
from service import request, validate, verify_response
ID=re.compile(r'[a-f0-9]{32}\.json')
MAX=8192

def safe_read(path,limit=MAX):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):raise ValueError('not file')
        b=f.read(limit+1)
    if len(b)>limit:raise ValueError('limit')
    return json.loads(b)

def write_once(path,obj):
    """Publish fully written content atomically; never replace existing receipt."""
    raw=canon(obj);tmp=path.parent/('.tmp-'+os.urandom(16).hex())
    try:
        with os.fdopen(os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        os.link(tmp,path)
        return True
    except FileExistsError:return False
    finally:tmp.unlink(missing_ok=True)

def endpoint(port,key,envelope):
    if type(port) is not int or not 1<=port<=65535:raise ValueError('port')
    # No caller-supplied host, URL, headers or network forwarding.
    req=urllib.request.Request(f'http://127.0.0.1:{port}/v1/message',data=canon(envelope),headers={'Content-Type':'application/json'},method='POST')
    # Disable proxy environment for loopback; refuse redirects.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kw):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=5) as r:
        raw=r.read(262145)
        if len(raw)>262144:raise ValueError('response too long')
        result=json.loads(raw)
    verify_response(key,envelope,result)
    return result

def dirs(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError('private mailbox missing')
    for name in ('requests','receipts'):
        p=root/name
        if p.is_symlink() or not p.is_dir():raise ValueError('missing mailbox directory')
    return root/'requests',root/'receipts'

def drain(root,port,key):
    incoming,outgoing=dirs(root);count=0
    for p in sorted(incoming.glob('*.json')):
        if not ID.fullmatch(p.name):continue
        dest=outgoing/p.name
        if dest.exists() or dest.is_symlink():continue
        try:
            envelope=safe_read(p);b=validate(key,envelope)
            if p.stem!=b['id']:continue
            receipt=endpoint(port,key,envelope)
            if write_once(dest,receipt):count+=1
            if count>=256:break
        except (ValueError,KeyError,TypeError,OSError,urllib.error.URLError):
            # Invalid/expired requests never reach the service. A lost local response can
            # retry the IDENTICAL envelope only while valid; P07 deduplicates submit IDs.
            continue
    return count

def main():
    p=argparse.ArgumentParser();p.add_argument('--mailbox',required=True);sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('serve');q.add_argument('--ready',required=True);q.add_argument('--once',action='store_true')
    q=sub.add_parser('submit');q.add_argument('--text-file',required=True)
    q=sub.add_parser('status');q.add_argument('target')
    q=sub.add_parser('receive');q.add_argument('--cursor',type=int,default=0)
    q=sub.add_parser('receipt');q.add_argument('id')
    a=p.parse_args();os.umask(0o077);key=key_from_env();incoming,outgoing=dirs(a.mailbox)
    if a.cmd=='serve':
        while True:
            try:drain(a.mailbox,int(Path(a.ready).read_text().strip()),key)
            except (OSError,ValueError):pass
            if a.once:return
            time.sleep(1)
    elif a.cmd=='receipt':
        if not ID.fullmatch(a.id+'.json'):raise ValueError('id')
        envelope=safe_read(incoming/(a.id+'.json'));result=safe_read(outgoing/(a.id+'.json'),262144)
        print(json.dumps(verify_response(key,envelope,result)))
    else:
        if a.cmd=='submit':
            with open(a.text_file,'rb') as f:raw=f.read(2049)
            if not 0<len(raw)<=2048:raise ValueError('text bound')
            envelope=request(key,'submit',text=raw.decode())
        elif a.cmd=='status':envelope=request(key,'status',target=a.target)
        else:envelope=request(key,'receive',cursor=a.cursor)
        b=validate(key,envelope)
        if not write_once(incoming/(b['id']+'.json'),envelope):raise RuntimeError('duplicate id')
        print(b['id'])
if __name__=='__main__':main()
