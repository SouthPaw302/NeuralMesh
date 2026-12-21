"""Synthetic qualification with literal expected outcomes and serial/parallel checks."""
import json, unittest, hashlib
from runtime import run_batch, fingerprint, validate

def task(i,kind,**payload): return {"id":i,"kind":kind,"payload":payload}
CASES=[
 (task("math","arithmetic",values=[3,-1,5,8]),{"sum":15,"min":-1,"max":8,"count":4}),
 (task("text","text_stats",text="One fish two fish"),{"characters":17,"words":4,"unique_words":3}),
 (task("ids","extract_ids",text="K17 is linked to B42; K17."),{"ids":["K17","B42"]}),
 (task("search","lexical_search",query="lake weather",documents=[{"id":"b","text":"lake weather report"},{"id":"a","text":"lake weather forecast"},{"id":"c","text":"weather station"},{"id":"d","text":"unrelated"}]),{"hits":[{"id":"a","matched_terms":2},{"id":"b","matched_terms":2},{"id":"c","matched_terms":1}]}),
 (task("tally","tally",key="state",rows=[{"state":"ok"},{"state":"error"},{"state":"ok"}]),{"counts":{"ok":2,"error":1},"total":3}),
 (task("digest","digest",text="abc"),{"sha256":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"}),
]
BAD=[task("unknown","shell",command="echo no"),task("bad_math","arithmetic",values=[True,4]),task("bad_search","lexical_search",query="",documents=[]),task("bad_text","text_stats",text="x"*100001)]
class Tests(unittest.TestCase):
 def test_expected_and_integrity(self):
  tasks=[t for t,_ in CASES]+BAD; result=run_batch(tasks,3)
  for r,t,(_,expected) in zip(result["receipts"],tasks,CASES):
   self.assertEqual(r["status"],"done");self.assertEqual(r["result"],expected)
   self.assertEqual(r["input_sha256"],fingerprint(t));self.assertEqual(r["result_sha256"],fingerprint(expected))
  self.assertTrue(all(r["status"]=="rejected" for r in result["receipts"][len(CASES):]))
 def test_duplicate(self):
  with self.assertRaises(ValueError):validate([CASES[0][0]]*2,2)
 def test_worker_cap(self):
  with self.assertRaises(ValueError):validate([CASES[0][0]],5)
 def test_field_rejection(self):
  r=run_batch([task("extra","digest",text="abc",path="/tmp/no")],1)
  self.assertEqual(r["receipts"][0]["status"],"rejected")
 def test_serial_parallel(self):
  tasks=[t for t,_ in CASES]
  a=run_batch(tasks,1);b=run_batch(tasks,3)
  self.assertEqual([r["result_sha256"] for r in a["receipts"]],[r["result_sha256"] for r in b["receipts"]])

def main():
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests)
 test=unittest.TextTestRunner(verbosity=2).run(suite)
 if not test.wasSuccessful():raise SystemExit(1)
 # Real deterministic payload, no artificial sleep. 24 text processing tasks.
 payload="alpha beta gamma delta "*4000
 workload=[task(f"bench-{i}","text_stats",text=payload) for i in range(24)]
 a=run_batch(workload,1);b=run_batch(workload,3)
 expected={"characters":92000,"words":16000,"unique_words":4}
 assert all(r.get("result")==expected for r in a["receipts"]+b["receipts"])
 assert [r["result_sha256"] for r in a["receipts"]]==[r["result_sha256"] for r in b["receipts"]]
 print(json.dumps({"unit_tests":test.testsRun,"correct_fixture_tasks":len(CASES),"invalid_tasks_rejected":len(BAD),"benchmark_tasks":len(workload),"serial":a,"parallel":b},indent=2))
if __name__=="__main__": main()
