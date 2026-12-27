import tempfile,unittest,uuid,json,pathlib,copy
from protocol import *
HERE=pathlib.Path(__file__).resolve().parent
class Test(unittest.TestCase):
 def setUp(self):
  self.fix=json.loads((HERE/"fixtures.json").read_text());self.h=self.fix["holdout"][0];self.q=self.fix["holdout"][-1];self.top=topology();self.d,self.s,self.f=self.top.triangles()[0];self.c=self.top.roles["C"][0];self.lock={m:{"repo":m,"revision":"rev"}for m in ["worker","coder","cortex"]};self.run=str(uuid.uuid4());self.tmp=tempfile.TemporaryDirectory();self.bus=Ledger(pathlib.Path(self.tmp.name)/"events.sqlite",self.top,[self.h,self.q],self.run,self.lock)
 def tearDown(self):self.bus.close();self.tmp.cleanup()
 def wrap(self,t,n,p,ps=(),lineage=None,verified=False,rev=None):
  return envelope(self.run,t["id"],n,rev or(DET if t["kind"]!="semantic"or n.role=="C"else revision(self.lock,n)),p,ps,lineage,0,1 if verified else .5,verified)
 def ds(self,t,ans):
  d=self.bus.admit(self.wrap(t,self.d,{"focus":"task"}));s=self.bus.admit(self.wrap(t,self.s,{"answer":ans},[d],d["lineage_hops"]+[self.s.id]));return d,s
 def gate(self,t,d,s,ans,accepted,verified,mode):
  return self.wrap(t,self.f,{"answer_ref":s["envelope_hash"],"accepted":accepted,"independent_judge":ans,"verification_class":mode},[d,s],s["lineage_hops"]+[self.f.id],verified)
 def test_all_hard_routes(self):
  for t in self.fix["holdout"]:
   if t["kind"]!="semantic":self.assertTrue(checker(t,solve_hard(t)))
 def test_sem_structure(self):
  self.assertTrue(structured_semantic(self.q,{"answer":"contradicted","evidence":["A"]}));self.assertFalse(structured_semantic(self.q,{"answer":"supported","evidence":["X"]}))
  self.assertFalse(structured_semantic(self.q,{"answer":"supported","evidence":[]}));self.assertTrue(structured_semantic(self.q,{"answer":"insufficient","evidence":[]}))
 def test_sem_agreement_not_hard(self):
  a={"answer":"contradicted","evidence":["A"]};d,s=self.ds(self.q,a);f=self.bus.admit(self.gate(self.q,d,s,a,True,False,"semantic_supported"));self.assertFalse(f["symbolic_verified"])
 def test_sem_disagreement_rejected(self):
  a={"answer":"contradicted","evidence":["A"]};b={"answer":"supported","evidence":["A"]};d,s=self.ds(self.q,a)
  with self.assertRaises(Reject):self.bus.admit(self.gate(self.q,d,s,b,True,False,"semantic_supported"))
 def test_sem_cannot_certify(self):
  a={"answer":"contradicted","evidence":["A"]};d,s=self.ds(self.q,a)
  with self.assertRaises(Reject):self.bus.admit(self.gate(self.q,d,s,a,True,True,"semantic_supported"))
 def test_hard_solver(self):
  a=solve_hard(self.h);d,s=self.ds(self.h,a);f=self.bus.admit(self.gate(self.h,d,s,None,True,True,"deterministic_verified"));self.assertTrue(f["symbolic_verified"])
 def test_hard_wrong_rehashed(self):
  d,s=self.ds(self.h,999999)
  with self.assertRaises(Reject):self.bus.admit(self.gate(self.h,d,s,None,True,True,"deterministic_verified"))
 def test_hard_f_no_llm(self):
  a=solve_hard(self.h);d,s=self.ds(self.h,a)
  with self.assertRaises(Reject):self.bus.admit(self.gate(self.h,d,s,{"answer":"pass"},True,True,"deterministic_verified"))
 def test_wrong_pinned_model(self):
  with self.assertRaises(Reject):self.bus.admit(self.wrap(self.q,self.d,{"focus":"x"},rev="different"))
 def test_readout_exact(self):
  a=solve_hard(self.h);d,s=self.ds(self.h,a);f=self.bus.admit(self.gate(self.h,d,s,None,True,True,"deterministic_verified"))
  with self.assertRaises(Reject):self.bus.admit(self.wrap(self.h,self.c,{"answer":a+1,"claim":f["envelope_hash"],"verification_class":"deterministic_verified"},[f],f["lineage_hops"]+[self.c.id],True))
  ok=self.bus.admit(self.wrap(self.h,self.c,{"answer":a,"claim":f["envelope_hash"],"verification_class":"deterministic_verified"},[f],f["lineage_hops"]+[self.c.id],True));self.assertTrue(ok["symbolic_verified"])
 def test_duplicate(self):
  e=self.wrap(self.h,self.d,{"focus":"x"});self.bus.admit(e)
  with self.assertRaises(Reject):self.bus.admit(e)
 def test_seed_fresh(self):self.assertTrue(all(x["id"].startswith("GS2-")for x in self.fix["holdout"]));self.assertEqual(len(set(x["id"]for x in self.fix["calibration"]+self.fix["holdout"])),36)
if __name__=="__main__":unittest.main()
