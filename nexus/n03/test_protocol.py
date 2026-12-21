import copy,json,unittest
from protocol import execute,verify,check_plan,fingerprint
def task(i,k,**p):return {"id":i,"kind":k,"payload":p}
def ref(i,*path):return {"$ref":{"task":i,"path":list(path)}}
PLAN=[
 task("combined","arithmetic",values=[ref("left","sum"),ref("right","sum")]),
 task("left","arithmetic",values=[2,3]),
 task("right","arithmetic",values=[10,-3]),
 task("id","extract_ids",text="Record A12, B34, A12"),
 task("id-hash","digest",text=ref("id","ids",0)),
 task("wrong-index","digest",text=ref("id","ids",9)),
 task("invalid","arithmetic",values=[True]),
 task("dependent","arithmetic",values=[ref("invalid","sum"),1]),
]
def rehash(events):
 prev="0"*64
 for e in events:
  e["previous_sha256"]=prev;e["sha256"]=fingerprint({k:v for k,v in e.items() if k!="sha256"});prev=e["sha256"]
class Test(unittest.TestCase):
 def test_pipeline(self):
  r=execute(PLAN,3);p=r["verification"]
  self.assertTrue(p["verified"]);self.assertEqual(r["counts"],{"done":5,"rejected":1,"blocked":0,"skipped":2})
  self.assertEqual(p["results"]["combined"],{"sum":12,"max":7,"min":5,"count":2})
  self.assertEqual(p["results"]["id"],{"ids":["A12","B34"]})
  self.assertEqual(p["results"]["id-hash"]["sha256"],__import__("hashlib").sha256(b"A12").hexdigest())
 def test_cycle(self):
  with self.assertRaises(ValueError):check_plan([task("x","digest",text=ref("y","sha256")),task("y","digest",text=ref("x","sha256"))],1)
 def test_unknown(self):
  with self.assertRaises(ValueError):check_plan([task("x","digest",text=ref("y","sha256"))],1)
 def test_duplicate(self):
  with self.assertRaises(ValueError):check_plan([PLAN[0],PLAN[0]],1)
 def test_unsupported(self):
  with self.assertRaises(ValueError):check_plan([task("x","shell",command="no")],1)
 def test_blocked_model(self):
  p=[task("gen","generate",prompt="test",max_new_tokens=8),task("after","text_stats",text=ref("gen","text"))]
  r=execute(p);self.assertEqual(r["counts"],{"done":0,"rejected":0,"blocked":1,"skipped":1})
 def test_tamper(self):
  r=execute(PLAN);e=copy.deepcopy(r["ledger"]);e[1]["body"]["dependencies"].append("wrong")
  with self.assertRaises(ValueError):verify(PLAN,e,1)
 def test_rehashed_bad_reference(self):
  r=execute(PLAN);e=copy.deepcopy(r["ledger"]);msg=next(x for x in e if x["correlation_id"]=="combined" and x["type"]=="task.request")
  msg["body"]["task"]["payload"]["values"]=[8,8];msg["body"]["input_sha256"]=fingerprint(msg["body"]["task"]);rehash(e)
  with self.assertRaises(ValueError):verify(PLAN,e,1)
 def test_rehashed_bad_receipt(self):
  r=execute(PLAN);e=copy.deepcopy(r["ledger"]);msg=next(x for x in e if x["correlation_id"]=="left" and x["type"]=="task.result")
  msg["body"]["input_sha256"]="0"*64;rehash(e)
  with self.assertRaises(ValueError):verify(PLAN,e,1)
 def test_model_cap(self):
  with self.assertRaises(ValueError):check_plan([task("a","generate",prompt="a",max_new_tokens=1),task("b","generate",prompt="b",max_new_tokens=1)],1)
if __name__=="__main__":
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(Test)
 t=unittest.TextTestRunner(verbosity=2).run(suite)
 if not t.wasSuccessful():raise SystemExit(1)
 r=execute(PLAN,3);print(json.dumps({"unit_tests":t.testsRun,"plan":PLAN,"run":r},indent=2))
