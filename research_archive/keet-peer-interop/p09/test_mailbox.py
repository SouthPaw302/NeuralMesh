import copy,os,sqlite3,tempfile,time,unittest,sys
from pathlib import Path
from mailbox import drain,dirs,write_once,safe_read,request,verify_response
from service import signed
from qualify import launch,stop,until
import p06_node
class Tests(unittest.TestCase):
 def test_native_file_bridge(self):
  with tempfile.TemporaryDirectory() as d:
   base=Path(d);root=base/'private';root.mkdir();(root/'requests').mkdir();(root/'receipts').mkdir()
   incoming,outgoing=dirs(root);k=os.urandom(32);t=os.urandom(32);transport={'NEXUS_LOCAL_KEY':t.hex()};env={**transport,'NEXUS_BRIDGE_KEY':k.hex()}
   peer=receiver=svc=None
   try:
    peer,pp=launch('p06_node.py',['--db',base/'peer.db','--source','service','--target','peer','--ready',base/'peer.ready'],transport,base/'peer.ready')
    receiver,rp=launch('p06_node.py',['--db',base/'in.db','--source','peer','--target','service','--ready',base/'in.ready'],transport,base/'in.ready')
    svc,port=launch('service.py',['--db',base/'service.db','--ready',base/'service.ready','--fixture-peer-port',pp,'--fixture-inbox',base/'in.db'],env,base/'service.ready')
    def put(e):p=incoming/(e['body']['id']+'.json');self.assertTrue(write_once(p,e));return outgoing/p.name
    def get(e):
     dst=put(e);self.assertEqual(drain(root,port,k),1);return verify_response(k,e,safe_read(dst,262144))
    send=request(k,'submit',text='fixture private mailbox');dst=put(send)
    self.assertEqual(drain(root,port,k),1)
    self.assertEqual(verify_response(k,send,safe_read(dst))['state'],'queued')
    self.assertEqual(drain(root,port,k),0)
    result=until(lambda:get(request(k,'status',target=send['body']['id'])),lambda v:v['state']=='fixture_received')
    self.assertEqual(result['state'],'fixture_received')
    # A missing synced receipt may cause exact same signed request to be reread, not resent.
    dst.unlink();self.assertEqual(drain(root,port,k),1)
    with sqlite3.connect(base/'peer.db') as c:self.assertEqual(c.execute('select count(*) from inbox').fetchone()[0],1)
    bad=request(os.urandom(32),'submit',text='bad');bad_dst=put(bad)
    old=request(k,'submit',text='expired',now=int(time.time())-100);old_dst=put(old)
    wrong=request(k,'submit',text='wrong file');write_once(incoming/('e'*32+'.json'),wrong)
    self.assertEqual(drain(root,port,k),0);self.assertFalse(bad_dst.exists());self.assertFalse(old_dst.exists())
    p06_node.send(rp,t,p06_node.make(t,'peer','service','fixture inbound'))
    rec=until(lambda:get(request(k,'receive')),lambda v:len(v['events'])==1)
    self.assertEqual(rec['events'][0]['text'],'fixture inbound')
    self.assertEqual(get(request(k,'receive',cursor=rec['cursor']))['events'],[])
    with sqlite3.connect(base/'peer.db') as c:self.assertEqual(c.execute('select count(*) from inbox').fetchone()[0],1)
   finally:
    for p in (svc,receiver,peer):
     stop(p)
     if p and p.stderr:p.stderr.close()
 def test_refuse_symlinks(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'real').write_text('{}');(p/'link').symlink_to(p/'real')
   with self.assertRaises(OSError):safe_read(p/'link')
   self.assertFalse(write_once(p/'link',{'other':True}));self.assertEqual((p/'real').read_text(),'{}')
 def test_publish_once(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'item';self.assertTrue(write_once(p,{'state':'first'}))
   self.assertFalse(write_once(p,{'state':'second'}));self.assertEqual(safe_read(p),{'state':'first'})
if __name__=='__main__':unittest.main()
