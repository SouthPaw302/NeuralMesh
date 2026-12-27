import copy,random,tempfile,unittest,uuid,sqlite3
from pathlib import Path
from core import *
class Core(unittest.TestCase):
 def setUp(self):
  self.top=Topology();self.d,self.s,self.f=self.top.triangles()[0];self.c=self.top.roles["C"][0]
  self.task={"id":"t","kind":"arithmetic","spec":{"expression":"x*y","values":{"x":7,"y":6}},"prompt":"7 times 6"}
  self.other={**self.task,"id":"u"};self.run=str(uuid.uuid4());self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"ledger.sqlite";self.bus=Bus(self.path,self.top,[self.task,self.other],self.run)
 def tearDown(self):
  self.bus.close();self.tmp.cleanup()
 def d0(self,task="t",attempt=0):return self.bus.admit(envelope(self.run,task,self.d,"test",{"focus":"multiply"},attempt=attempt))
 def solver(self,answer=42,task="t",attempt=0):
  d=self.d0(task,attempt);s=self.bus.admit(envelope(self.run,task,self.s,"test",{"answer":answer},[d],d["lineage_hops"]+[self.s.id],attempt))
  return d,s
 def f0(self,d,s,verdict="pass"):
  checked=checker(self.task,s["payload"]["answer"])
  return self.bus.admit(envelope(self.run,s["task_id"],self.f,"test",{"answer_ref":s["envelope_hash"],"check":checked,"accepted":bool(checked and verdict=="pass"),"verdict":verdict},[d,s],s["lineage_hops"]+[self.f.id],s["attempt"],1. if checked else 0.,bool(checked)))
 def readout(self,f,answer=42):return envelope(self.run,"t",self.c,"test",{"answer":answer,"claims":[f["envelope_hash"]]},[f],f["lineage_hops"]+[self.c.id],f["attempt"],1.,True)
 def test_topology(self):
  d=self.top.describe();self.assertEqual(d["nodes"],21);self.assertGreater(d["triangles"],20);self.assertEqual(d["max_dag_hops"],3)
  self.assertEqual([len(self.top.roles[r])for r in ROLES],[6,10,4,1])
 def test_all_nodes_eligible(self):
  flat={n.id for t in self.top.triangles()for n in t};self.assertEqual(len(flat),20)
 def test_rename_equivariance(self):
  mapping={n:"id-"+str(i)for i,n in enumerate(reversed(list(self.top.nodes)))}
  other=Topology(pools(mapping))
  self.assertEqual({(mapping[a],mapping[b])for a,b in self.top.edges},other.edges)
  for i in range(20):
   a=Adaptive().pick(self.top,i,0,False,set());b=Adaptive().pick(other,i,0,False,set())
   self.assertEqual([n.key for n in a],[n.key for n in b])
 def test_pool_order_invariant(self):
  ns=list(pools());random.Random(18).shuffle(ns);other=Topology(ns);self.assertEqual(self.top.edges,other.edges)
 def test_aggregate_permutations(self):
  baseline=[42,43,42,44]
  for i in range(100):
   a=list(baseline);random.Random(i).shuffle(a);self.assertEqual(aggregate(a),42)
  self.assertEqual(aggregate([44,42]),aggregate([42,44]))
 def test_valid_triangle(self):
  d,s=self.solver();f=self.f0(d,s);r=self.bus.admit(self.readout(f));self.assertTrue(r["symbolic_verified"]);self.assertEqual(len(r["lineage_hops"]),4)
 def test_duplicate(self):
  d=self.d0()
  with self.assertRaises(Reject):self.bus.admit(d)
 def test_tamper(self):
  d=self.d0();d["payload"]["focus"]="tampered"
  with self.assertRaises(Reject):validation(d)
 def test_rehashed_wrong(self):
  d,s=self.solver(99)
  bad=envelope(self.run,"t",self.f,"test",{"answer_ref":s["envelope_hash"],"check":True,"accepted":True,"verdict":"pass"},[d,s],s["lineage_hops"]+[self.f.id],symbolic=True)
  with self.assertRaises(Reject):self.bus.admit(bad)
  f=self.f0(d,s);self.assertFalse(f["payload"]["accepted"])
  with self.assertRaises(Reject):self.bus.admit(self.readout(f))
 def test_rejected_falsifier(self):
  d,s=self.solver();f=self.f0(d,s,"reject");self.assertFalse(f["payload"]["accepted"])
  with self.assertRaises(Reject):self.bus.admit(self.readout(f))
 def test_cortex_not_new_claim(self):
  d,s=self.solver();f=self.f0(d,s)
  with self.assertRaises(Reject):self.bus.admit(self.readout(f,43))
 def test_missing_parent(self):
  d=envelope(self.run,"t",self.d,"test",{"focus":"x"})
  s=envelope(self.run,"t",self.s,"test",{"answer":42},[d],[self.d.id,self.s.id])
  with self.assertRaises(Reject):self.bus.admit(s)
 def test_cross_task(self):
  d=self.d0("u")
  s=envelope(self.run,"t",self.s,"test",{"answer":42},[d],[self.d.id,self.s.id])
  with self.assertRaises(Reject):self.bus.admit(s)
 def test_cross_run(self):
  e=envelope(str(uuid.uuid4()),"t",self.d,"test",{"focus":"x"})
  with self.assertRaises(Reject):self.bus.admit(e)
 def test_cycle_lineage(self):
  d,s=self.solver();e=envelope(self.run,"t",self.f,"test",{"answer_ref":s["envelope_hash"],"check":True,"accepted":True,"verdict":"pass"},[d,s],[self.d.id,self.d.id,self.f.id],symbolic=True)
  with self.assertRaises(Reject):self.bus.admit(e)
 def test_bad_retry(self):
  e=envelope(self.run,"t",self.d,"test",{},attempt=3)
  with self.assertRaises(Reject):validation(e)
 def test_bad_numeric(self):
  with self.assertRaises(ValueError):envelope(self.run,"t",self.d,"test",{"float":float("nan")})
 def test_never_execute_ast(self):
  for text in ['__import__("os").system("echo NO")','open("x")','[x for x in y]','x**999999','x.y','True','x/2']:
   with self.assertRaises((Reject,SyntaxError)):bounded_expr(text,{"x":5,"y":2})
 def test_exact_expression(self):self.assertEqual(bounded_expr("(x+y)*3",{"x":4,"y":2}),18)
 def test_json_duplicate_reject(self):
  with self.assertRaises(Reject):strict_load('{"a":1,"a":2}')
 def test_unknown_not_certified(self):self.assertIsNone(checker({"kind":"open"},"not a checked fact"))
 def test_schema_not_coercion(self):
  t={"kind":"schema","spec":{"record":{"a":3,"b":True},"mapping":{"x":"a","y":"b"}}}
  self.assertTrue(checker(t,{"x":3,"y":True}));self.assertFalse(checker(t,{"x":"3","y":1}))
 def test_recovery(self):
  d,s=self.solver();f=self.f0(d,s);before=self.bus.export();self.bus.close();self.bus=Bus(self.path,self.top,[self.task,self.other],self.run)
  self.assertEqual(self.bus.export(),before);self.bus.admit(self.readout(f))
 def test_lease_replay_capacity(self):
  now=[0];l=LeaseBook(1,lambda:now[0]);a=l.acquire("x",1)
  with self.assertRaises(Reject):l.acquire("x")
  with self.assertRaises(Reject):l.acquire("y")
  now[0]=2;b=l.acquire("x",5);self.assertFalse(l.valid(a));self.assertNotEqual(a[1],b[1])
  with self.assertRaises(Reject):l.finish(a)
  l.finish(b)
 def test_slow_quarantine_recovery(self):
  ns=self.top.roles["D"];a=Adaptive()
  for _ in range(8):
   for n in ns[1:]:a.observe(n,True,10,10)
   a.observe(ns[0],False,90,25)
  self.assertTrue(a.records[ns[0].key]["quarantine"])
  for _ in range(5):a.observe(ns[0],True,10,10)
  self.assertFalse(a.records[ns[0].key]["quarantine"])
 def test_adaptive_scoring(self):
  a=Adaptive();x,y=self.top.roles["D"][:2]
  for _ in range(4):a.observe(x,True,10,5);a.observe(y,False,20,15)
  self.assertGreater(a.score(x),a.score(y))
 def test_eligibility_bad_edge(self):
  d=self.d0();s=next(n for n in self.top.roles["S"] if (self.d.id,n.id)not in self.top.edges)
  with self.assertRaises(Reject):self.bus.admit(envelope(self.run,"t",s,"test",{"answer":42},[d],[self.d.id,s.id]))
 def test_arrival_order_of_independent_claims(self):
  a=self.d0("t");b=self.d0("u");self.assertEqual({x["task_id"]for x in self.bus.export()},{"t","u"})
  self.assertEqual(aggregate([a["payload"],b["payload"]]),aggregate([b["payload"],a["payload"]]))
 def test_falsifier_wrong_reference(self):
  d,s=self.solver()
  bad=envelope(self.run,"t",self.f,"test",{"answer_ref":"0"*64,"check":True,"accepted":True,"verdict":"pass"},[d,s],s["lineage_hops"]+[self.f.id],symbolic=True)
  with self.assertRaisesRegex(Reject,"reference mismatch"):self.bus.admit(bad)
 def test_pinned_model_revision(self):
  self.bus.close()
  self.bus=Bus(self.path,self.top,[self.task,self.other],self.run,{"worker":"expected","coder":"expected","cortex":"expected"})
  with self.assertRaisesRegex(Reject,"revision mismatch"):self.d0()
  self.bus.admit(envelope(self.run,"t",self.d,"expected",{"focus":"x"}))
 def test_bounded_budget_leases(self):
  l=LeaseBook(2);a=l.acquire(1);b=l.acquire(2)
  with self.assertRaises(Reject):l.acquire(3)
  l.finish(a);l.finish(b);self.assertEqual(l.active,{})
if __name__=="__main__":unittest.main()
