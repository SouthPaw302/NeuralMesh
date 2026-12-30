import unittest,tempfile,hashlib,threading,concurrent.futures
from pathlib import Path
from provider import *
class BrokerTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"broker.sqlite";self.b=Broker(self.path,["Nexus","QuickFixConnect"]);self.e=envelope("Nexus","n1","task.compute","synthetic","synthetic subject","calculate 2 + 2");self.j=self.b.submit(self.e);self.h=digest(self.e)
 def tearDown(self):self.b.close();self.tmp.cleanup()
 def approved(self): self.b.approve(self.j,self.h,"owner approved synthetic test")
 def claim(self):self.approved();return self.b.claim(self.j)
 def sent(self):
  c=self.claim();self.b.sent(self.j,c["dispatch_key"],"p1");return c
 def acked(self):
  c=self.sent();ack={"source":"google-email","message_ref":"ack1","task_ref":"task1","verified_by_host":True};self.b.acknowledge(self.j,c["dispatch_key"],"p1",ack);return c,ack
 def test_submission_retry(self):self.assertEqual(self.b.submit(self.e),self.j)
 def test_nonce_conflict(self):
  with self.assertRaises(ValueError):self.b.submit({**self.e,"body":"different"})
 def test_project_denied(self):
  with self.assertRaises(ValueError):self.b.submit(envelope("Other","x","task.compute","public","t","b"))
 def test_project_scope(self):
  b=Broker(self.path,["QuickFixConnect"])
  try:
   with self.assertRaises(ValueError):b.status(self.j)
  finally:b.close()
 def test_distinct_projects_same_nonce(self):self.assertNotEqual(self.j,self.b.submit(envelope("QuickFixConnect","n1","task.compute","synthetic","t","b")))
 def test_no_private_data(self):
  with self.assertRaises(ValueError):envelope("Nexus","n2","task.compute","private","t","b")
 def test_text_owner_only(self):
  with self.assertRaises(ValueError):envelope("Nexus","n2","channel.text","synthetic","t","b")
 def test_cli_not_configured(self):
  with self.assertRaises(ValueError):envelope("Nexus","n2","workspace.cli","synthetic","t","b")
 def test_no_header_injection(self):
  with self.assertRaises(ValueError):envelope("Nexus","n2","task.compute","synthetic","t\nBCC","b")
 def test_bound(self):
  with self.assertRaises(ValueError):envelope("Nexus","n2","task.compute","synthetic","t","a"*4097)
 def test_no_route_injection(self):
  with self.assertRaises(ValueError):self.b.submit({**self.e,"route":"attacker"})
 def test_no_claim_without_approval(self):
  with self.assertRaises(ValueError):self.b.claim(self.j)
 def test_approval_binding(self):
  with self.assertRaises(ValueError):self.b.approve(self.j,"0"*64,"approve")
 def test_approval_retry(self):self.approved();self.approved();self.assertEqual(self.b.verify()["events"],2)
 def test_fixed_destination(self):self.assertEqual(self.claim()["to"],"gemini@google.com")
 def test_no_second_claim(self):
  self.claim()
  with self.assertRaises(ValueError):self.b.claim(self.j)
 def test_concurrent_claim(self):
  self.approved()
  def attempt(_):
   b=Broker(self.path,["Nexus"])
   try:b.claim(self.j);return True
   except ValueError:return False
   finally:b.close()
  with concurrent.futures.ThreadPoolExecutor(4) as ex:self.assertEqual(sum(ex.map(attempt,range(4))),1)
 def test_uncertain_fail_closed(self):
  c=self.claim();self.b.uncertain(self.j,c["dispatch_key"],"timeout")
  with self.assertRaises(ValueError):self.b.claim(self.j)
 def test_wrong_dispatch(self):
  self.claim()
  with self.assertRaises(ValueError):self.b.sent(self.j,"wrong","p1")
 def test_send_retry(self):
  c=self.sent();self.b.sent(self.j,c["dispatch_key"],"p1");self.assertEqual(self.b.verify()["events"],4)
 def test_unverified_ack(self):
  c=self.sent()
  with self.assertRaises(ValueError):self.b.acknowledge(self.j,c["dispatch_key"],"p1",{"source":"google-email","message_ref":"a","task_ref":"t","verified_by_host":False})
 def test_ack_binding(self):
  c=self.sent()
  with self.assertRaises(ValueError):self.b.acknowledge(self.j,c["dispatch_key"],"bad",{"source":"google-email","message_ref":"a","task_ref":"t","verified_by_host":True})
 def test_ack_retry(self):
  c,a=self.acked();self.b.acknowledge(self.j,c["dispatch_key"],"p1",a);self.assertEqual(self.b.verify()["events"],5)
 def test_completion_requires_ack(self):
  c=self.sent()
  with self.assertRaises(ValueError):self.b.complete(self.j,c["dispatch_key"],"task1","4","a"*64)
 def test_result_binding(self):
  c,a=self.acked()
  with self.assertRaises(ValueError):self.b.complete(self.j,c["dispatch_key"],"other","4","a"*64)
 def test_complete_and_restart(self):
  c,a=self.acked();self.b.complete(self.j,c["dispatch_key"],"task1","4","a"*64);self.b.close();self.b=Broker(self.path,["Nexus"]);self.assertEqual(self.b.status(self.j)["result"]["body"],"4");self.assertEqual(self.b.verify()["events"],6)
 def test_result_collision(self):
  c,a=self.acked();self.b.complete(self.j,c["dispatch_key"],"task1","4","a"*64)
  with self.assertRaises(ValueError):self.b.complete(self.j,c["dispatch_key"],"task1","5","b"*64)
 def test_state_tampering(self):
  self.b.db.execute("UPDATE jobs SET state='completed' WHERE id=?",(self.j,))
  with self.assertRaises(ValueError):self.b.verify()
 def test_event_tampering(self):
  self.b.db.execute("UPDATE events SET hash=? WHERE job_id=?",("f"*64,self.j))
  with self.assertRaises(ValueError):self.b.verify()
if __name__=="__main__":unittest.main()
