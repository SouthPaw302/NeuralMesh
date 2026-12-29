import tempfile,unittest,json
from pathlib import Path
from swarm_observer import Observer,Trace,verify_chain
class ObserverTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.board=self.root/'native';self.board.mkdir();self.path=self.root/'trace';self.t=Trace(self.path);self.o=Observer(self.board,self.t);self.p=self.board/'board.jsonl'
 def tearDown(self):self.t.close();self.tmp.cleanup()
 def append(self,record,ending='\n'):
  with self.p.open('a') as f:f.write(json.dumps(record)+ending)
 def rows(self):return [json.loads(l) for l in self.path.read_text().splitlines()]
 def test_partial_dedup_and_gap(self):
  self.append({'seq':1,'agent':'alpha','text':'@beta task'},'');self.o.poll()
  self.assertEqual(self.rows(),[])
  with self.p.open('a') as f:f.write('\n')
  self.o.poll();self.o.poll();self.append({'seq':1,'agent':'alpha','text':'duplicate'});self.append({'seq':3,'agent':'beta','text':'[done]'});self.o.poll()
  self.assertEqual([x['kind'] for x in self.rows()],['board_message','duplicate_seq','sequence_gap','board_message'])
  self.assertEqual(verify_chain(self.path)['records'],4)
 def test_metadata_allowlist_and_text_off(self):
  (self.board/'members.json').write_text(json.dumps({'members':{'alpha':{'model':'gemini-helium-low','wake_mode':'mentions','last_read_seq':2,'secret':'not included','conversation_id':'private'}}}))
  self.append({'seq':1,'agent':'alpha','text':'sensitive sample','request_id':'private-id','author_conversation_id':'private-id'})
  self.o.poll();s=self.path.read_text()
  for v in ['sensitive sample','private-id','not included','conversation_id']:self.assertNotIn(v,s)
  self.assertIn('gemini-helium-low',s)
 def test_truncate_detect(self):
  self.append({'seq':1,'agent':'a','text':'a'*200});self.o.poll();self.p.write_text('');self.o.poll()
  self.assertEqual(self.rows()[-1]['kind'],'board_reset')
 def test_symlink_rejected(self):
  other=self.root/'other';other.write_text('{}');self.p.symlink_to(other)
  with self.assertRaises(ValueError):self.o.poll()
 def test_hash_tamper_rejected(self):
  self.append({'seq':1,'agent':'a','text':'test'});self.o.poll();r=self.rows()[0];r['agent']='b';self.path.write_text(json.dumps(r)+'\n')
  with self.assertRaises(ValueError):verify_chain(self.path)
if __name__=='__main__':unittest.main(verbosity=2)
