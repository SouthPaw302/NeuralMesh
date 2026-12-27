"""Candidate adapter for reviewed Keet-cli JSONL daemon, on an authorized host.
Upstream protocol reviewed at 82ee3f93f9fa2b67e2ce8e75fc13f5b8076d234d.
No automatic install, profile creation, room join, shell execution or live activation.
Operator binds one previously verified direct room. Test with synthetic RPC first.
"""
import hashlib
from p04_bridge import digest
from service import ALIAS
class KeetDaemonAdapter:
 def __init__(self, rpc, room_id):
  if not isinstance(room_id,str) or not room_id or len(room_id)>256:raise ValueError('room')
  self.rpc=rpc; self.room_id=room_id;self.online=False
 def checked(self,cmd,args,event_type):
  event=self.rpc(cmd,args)
  if not isinstance(event,dict) or event.get('type')!=event_type or not isinstance(event.get('room'),dict) or event['room'].get('roomId')!=self.room_id:raise RuntimeError('unverified daemon room or outcome')
  return event
 def send(self,body):
  if body['peer']!=ALIAS:raise ValueError('recipient')
  self.checked('current',{},'current')
  event=self.checked('send',{'text':body['text'],'format':'plain'},'sent')
  if event.get('text')!=body['text']:raise RuntimeError('unverified submission')
  # The upstream sent result means addChatMessage completed, NOT recipient delivery.
  return 'transport_submitted',digest({'type':'sent','job':body['id']})
 def poll(self):
  self.checked('current',{},'current')
  event=self.checked('messages',{'limit':30},'messages')
  result=[]
  for m in reversed(event.get('messages',[])):
   if not isinstance(m,dict) or m.get('local') is not False or not isinstance(m.get('key'),str) or not isinstance(m.get('text'),str) or not 0<len(m['text'].encode())<=2048:continue
   # Do not expose raw Keet room or device IDs. Inbound content is inert data.
   i=hashlib.sha256((self.room_id+'\0'+m['key']).encode()).hexdigest()
   result.append({'id':i,'text':m['text'],'source':ALIAS})
  return result
