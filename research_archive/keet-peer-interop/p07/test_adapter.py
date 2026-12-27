import unittest
from keet_adapter import KeetDaemonAdapter
from service import ALIAS
ROOM='synthetic-direct-room'
def event(t,**kw):return {'type':t,'room':{'roomId':ROOM},**kw}
class Tests(unittest.TestCase):
 def test_send_status_not_delivery(self):
  calls=[]
  def rpc(cmd,args):
   calls.append((cmd,args))
   return event('current') if cmd=='current' else event('sent',text=args['text'])
  k=KeetDaemonAdapter(rpc,ROOM); state,_=k.send({'peer':ALIAS,'text':'hello','id':'fixture'})
  self.assertEqual(state,'transport_submitted');self.assertEqual(calls,[('current',{}),('send',{'text':'hello','format':'plain'})])
 def test_wrong_room_no_send(self):
  calls=[]
  def rpc(cmd,args):calls.append(cmd);return {'type':'current','room':{'roomId':'wrong'}}
  with self.assertRaises(RuntimeError):KeetDaemonAdapter(rpc,ROOM).send({'peer':ALIAS,'text':'hello','id':'fixture'})
  self.assertEqual(calls,['current'])
 def test_no_other_peer(self):
  with self.assertRaises(ValueError):KeetDaemonAdapter(lambda *a:self.fail(),ROOM).send({'peer':'wrong','text':'hello','id':'fixture'})
 def test_poll_ignores_local(self):
  def rpc(cmd,args):return event('current') if cmd=='current' else event('messages',messages=[{'key':'new','text':'reply','local':False},{'key':'self','text':'hello','local':True}])
  a=KeetDaemonAdapter(rpc,ROOM);res=a.poll();self.assertEqual(len(res),1);self.assertEqual(res[0]['text'],'reply');self.assertEqual(a.poll(),res)
 def test_wrong_send_echo(self):
  def rpc(cmd,args):return event('current') if cmd=='current' else event('sent',text='not what we sent')
  with self.assertRaises(RuntimeError):KeetDaemonAdapter(rpc,ROOM).send({'peer':ALIAS,'text':'hello','id':'fixture'})
if __name__=='__main__':unittest.main()
