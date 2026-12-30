import tempfile,unittest,json
from pathlib import Path
from types import SimpleNamespace
from provider import Broker,envelope
from nexus_backend import register
class NexusBinding(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.b=Broker(self.p/'db',['Nexus']);self.lab=SimpleNamespace(backends={});self.e=envelope('Nexus','x','task.compute','synthetic','test','2+2');self.f=self.p/'request.json';self.f.write_text(json.dumps(self.e));self.stage=self.p/'stage';self.stage.mkdir()
 def tearDown(self):self.b.close();self.tmp.cleanup()
 def test_denied_before_submit(self):
  register(self.lab,self.b,lambda e,h:None,lambda o,s:True)
  with self.assertRaises(ValueError):self.lab.backends['gemini-provider-prepare'](self.f,self.stage,{})
  self.assertEqual(self.b.verify()['events'],0)
 def test_prepare_and_finish(self):
  register(self.lab,self.b,lambda e,h:'approved exact synthetic',lambda o,s:o['provider_ref']=='test-provider')
  r=self.lab.backends['gemini-provider-prepare'](self.f,self.stage,{})
  d=json.loads((self.stage/'dispatch.json').read_text());self.assertEqual(r['job_id'],d['job_id'])
  obs={'job_id':d['job_id'],'dispatch_key':d['dispatch_key'],'provider_ref':'test-provider','ack':{'source':'google-email','message_ref':'ack','task_ref':'task','verified_by_host':True},'task_ref':'task','body':'4'}
  f=self.p/'obs.json';f.write_text(json.dumps(obs));out=self.lab.backends['gemini-provider-finish'](f,self.stage,{})
  self.assertEqual(out['state'],'completed');self.assertEqual(self.b.verify()['events'],6)
  self.lab.backends['gemini-provider-finish'](f,self.stage,{});self.assertEqual(self.b.verify()['events'],6)
 def test_no_repeat_prepare(self):
  register(self.lab,self.b,lambda e,h:'approved exact synthetic',lambda o,s:True)
  self.lab.backends['gemini-provider-prepare'](self.f,self.stage,{})
  with self.assertRaises(ValueError):self.lab.backends['gemini-provider-prepare'](self.f,self.stage,{})
 def test_reject_untrusted_provider(self):
  register(self.lab,self.b,lambda e,h:'approved exact synthetic',lambda o,s:False)
  self.lab.backends['gemini-provider-prepare'](self.f,self.stage,{})
  d=json.loads((self.stage/'dispatch.json').read_text());obs={'job_id':d['job_id'],'dispatch_key':d['dispatch_key'],'provider_ref':'fake','ack':{'source':'google-email','message_ref':'a','task_ref':'t','verified_by_host':True},'task_ref':'t','body':'fake'}
  f=self.p/'obs.json';f.write_text(json.dumps(obs))
  with self.assertRaises(ValueError):self.lab.backends['gemini-provider-finish'](f,self.stage,{})
  self.assertEqual(self.b.status(d['job_id'])['state'],'dispatching')
if __name__=='__main__':unittest.main()
