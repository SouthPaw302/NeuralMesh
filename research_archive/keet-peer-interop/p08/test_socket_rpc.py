import json, unittest
from socket_rpc import SocketRPC
class FakeSocket:
    """Synthetic socket wire contract only. No OS socket or real Keet core."""
    def __init__(self, mode='good'):self.mode=mode;self.sent=[];self.parts=[]
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def settimeout(self,t):pass
    def sendall(self,data):
        req=json.loads(data);self.sent.append(req)
        result={'id':req['id'],'type':req['cmd'],'room':{'roomId':'fixture'}}
        if self.mode=='wrong':result['id']='wrong'
        if self.mode=='error':result['type']='error'
        if self.mode=='oversize':result['extra']='a'*270000
        if self.mode=='eof':self.parts=[];return
        raw=(json.dumps(result)+'\n').encode()
        self.parts=[raw[:4],raw[4:]]
    def recv(self,n):return self.parts.pop(0) if self.parts else b''
class Tests(unittest.TestCase):
    def rpc(self,mode='good'):
        s=FakeSocket(mode);return SocketRPC('/fixture.sock',connector=lambda *a:s),s
    def test_fragmented_correlated_reply(self):
        r,s=self.rpc();self.assertEqual(r('current',{})['room']['roomId'],'fixture');self.assertEqual(len(s.sent),1)
    def test_wrong_id_rejected(self):
        with self.assertRaises(RuntimeError):self.rpc('wrong')[0]('current',{})
    def test_error_rejected(self):
        with self.assertRaises(RuntimeError):self.rpc('error')[0]('send',{'text':'test'})
    def test_oversize_rejected(self):
        with self.assertRaises(RuntimeError):self.rpc('oversize')[0]('messages',{'limit':30})
    def test_eof_no_retry(self):
        r,s=self.rpc('eof')
        with self.assertRaises(RuntimeError):r('send',{'text':'test'})
        self.assertEqual(len(s.sent),1)
    def test_other_commands_rejected(self):
        r,s=self.rpc()
        with self.assertRaises(ValueError):r('use',{'roomId':'external'})
        self.assertEqual(s.sent,[])
    def test_oversize_request(self):
        r,s=self.rpc()
        with self.assertRaises(ValueError):r('send',{'text':'a'*9000})
        self.assertEqual(s.sent,[])
if __name__=='__main__':unittest.main()
