import copy,os,tempfile,time,unittest
from pathlib import Path
from bridge import *
from worker import run
class BridgeTest(unittest.TestCase):
 def setUp(self):
  self.key=os.urandom(32);self.h=fixture_hash(Path(__file__).parent);self.req=request(self.key,self.h)
 def test_valid(self):self.assertEqual(validate_request(self.req,self.key,self.h),self.req['body'])
 def test_tamper(self):
  r=copy.deepcopy(self.req);r['body']['op']='shell'
  with self.assertRaises(ValueError):validate_request(r,self.key,self.h)
 def test_signed_unapproved_operation(self):
  r=copy.deepcopy(self.req);r['body']['op']='send';r['mac']=mac(self.key,r['body'])
  with self.assertRaises(ValueError):validate_request(r,self.key,self.h)
 def test_expiry(self):
  r=request(self.key,self.h,now=100)
  with self.assertRaises(ValueError):validate_request(r,self.key,self.h,now=701)
 def test_wrong_fixture(self):
  with self.assertRaises(ValueError):validate_request(self.req,self.key,'0'*64)
 def test_wrong_key(self):
  with self.assertRaises(ValueError):validate_request(self.req,os.urandom(32),self.h)
 def test_replay_and_receipt(self):
  with tempfile.TemporaryDirectory() as d:
   n=[0]
   def e():n[0]+=1;return {'native_exit':0,'passed_tests':5}
   db=Path(d)/'state.db';a=run(self.req,db,self.key,e);b=run(self.req,db,self.key,e)
   self.assertEqual(a,b);self.assertEqual(n[0],1);self.assertEqual(verify_receipt(self.req,a,self.key)['status'],'passed')
 def test_indeterminate_no_retry(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'state.db';claim(db,self.req)
   r=run(self.req,db,self.key,lambda: self.fail("unexpected duplicate"))
   self.assertEqual(verify_receipt(self.req,r,self.key)['status'],'indeterminate')
 def test_receipt_binding(self):
  r=receipt(self.req,self.key,'passed',{});r['body']['actual_keet_message_delivered']=True
  with self.assertRaises(ValueError):verify_receipt(self.req,r,self.key)
 def test_wrong_request(self):
  r=receipt(self.req,self.key,'passed',{})
  with self.assertRaises(ValueError):verify_receipt(request(self.key,self.h),r,self.key)
if __name__=='__main__':unittest.main(verbosity=2)
