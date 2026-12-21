"""End-to-end finite qualification and reproducible checkpoint/benchmark."""
import argparse, hashlib,json,os,shutil,statistics,subprocess,sys,tempfile,time,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"n03"))
from protocol import execute, verify
from memory import Memory
from learning import Router
from nexus_tools import WORKERS

DOCUMENTS=[
 ("memory","Persistent archive retains facts across requests.","fixture-memory"),
 ("math","Arithmetic calculates addition of integers.","fixture-math"),
 ("network","Mailboxes exchange message data between peers.","fixture-network"),
 ("speed","Latency timing is measured in milliseconds.","fixture-speed"),
 ("restore","Checkpoint backup permits recovery after disruption.","fixture-restore"),
 ("learn","Training fits parameters using examples.","fixture-learn"),
 ("worker","A specialist executor performs a task.","fixture-worker"),
 ("hash","Checksum integrity verifies stored bytes.","fixture-hash"),
 ("text","Document language contains paragraphs.","fixture-text"),
 ("temperature","Celsius thermal measurements describe heat.","fixture-temperature"),
]
QUERIES=[("recall", "memory"),("sum","math"),("communication","network"),("efficiency","speed"),("resume","restore"),("adapt","learn"),("runner","worker"),("digest","hash"),("writing","text"),("fahrenheit","temperature")]
TRAIN=[
 ["add integer values","arithmetic"],["sum numbers in list","arithmetic"],["compute total integer quantities","arithmetic"],
 ["mean median variance","descriptive"],["statistics distribution mean","descriptive"],["calculate median of observations","descriptive"],
 ["sha256 hash string","digest"],["compute checksum bytes","digest"],["digest text hash","digest"],
 ["convert celsius fahrenheit","temperature"],["kelvin temperature conversion","temperature"],["celsius degrees heat","temperature"],
]
TEST=[
 ["sum integer quantities","arithmetic"],["add numbers","arithmetic"],
 ["mean of observations","descriptive"],["median variance distribution","descriptive"],
 ["checksum hash text","digest"],["sha256 bytes","digest"],
 ["fahrenheit conversion","temperature"],["kelvin degrees","temperature"],
]
def task(i,k,**p):return {"id":i,"kind":k,"payload":p}
def ref(i,*path):return {"$ref":{"task":i,"path":list(path)}}
PLAN=[
 task("aggregate","arithmetic",values=[10,20,30]),
 task("stats","descriptive",values=[10,20,30]),
 task("weighted","dot_product",left=[10,20,30],right=[1,2,3]),
 task("convert","temperature",celsius=20),
 task("check","threshold",value=ref("stats","mean"),limit=18),
 task("compare","threshold",value=ref("weighted","dot"),limit=ref("aggregate","sum")),
]
EXPECTED={"aggregate":{"sum":60,"min":10,"max":30,"count":3},"stats":{"mean":20,"median":20,"population_variance":200/3,"count":3},"weighted":{"dot":140},"convert":{"fahrenheit":68,"kelvin":293.15},"check":{"passed":True,"difference":2},"compare":{"passed":True,"difference":80}}
def filehash(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def checkpoint(path,memory,router):
    path.mkdir()
    memory.snapshot(path/"memory.sqlite")
    router.save(path/"router.json")
    manifest={"version":1,"files":{n:filehash(path/n) for n in ("memory.sqlite","router.json")}}
    (path/"manifest.json").write_text(json.dumps(manifest,indent=2))
def restore(path,anchor):
    if filehash(path/"manifest.json")!=anchor:raise ValueError("manifest anchor mismatch")
    m=json.loads((path/"manifest.json").read_text())
    if m["version"]!=1 or set(m["files"])!={"memory.sqlite","router.json"}:raise ValueError("invalid manifest")
    for n,h in m["files"].items():
        if filehash(path/n)!=h:raise ValueError("checkpoint digest mismatch")
    mem=Memory(path/"memory.sqlite");router=Router.load(path/"router.json")
    return {"memory_ids":[x["id"] for x in mem.rows("nexus")],"retrieval":[[q,mem.search("nexus",q,1)[0]["source"]] for q,_ in QUERIES],"predictions":[router.predict(q) for q,_ in TEST],"examples":len(router.examples)}
def score(router):return sum(router.predict(q)==k for q,k in TEST)
def hit_rate(mem,semantic):
    return sum(bool(r:=mem.search("nexus",q,1,semantic)) and r[0]["source"]=="fixture-"+k for q,k in QUERIES)
def ms(fn):
    t=time.perf_counter();result=fn();return (time.perf_counter()-t)*1000,result
class Tests(unittest.TestCase):
    def test_cooperative(self):
        r=execute(PLAN,3);self.assertEqual(r["verification"]["results"],EXPECTED);self.assertTrue(verify(PLAN,r["ledger"],3)["verified"])
    def test_invalid_tools(self):
        for k,p in [("dot_product",{"left":[1],"right":[1,2]}),("temperature",{"celsius":-300}),("threshold",{"value":True,"limit":1}),("descriptive",{"values":[]})]:
            with self.assertRaises(ValueError):WORKERS[k](p)
    def test_memory(self):
        with tempfile.TemporaryDirectory() as d:
            m=Memory(Path(d)/"db");a=m.put("a","archive","fixture",1);self.assertEqual(a,m.put("a","archive","fixture",1))
            m.put("b","archive","fixture",1);self.assertEqual(len(m.rows("a")),1);self.assertEqual(len(m.search("a","recall")),1)
            self.assertEqual(m.search("c","archive"),[])
            with m.connect() as c:c.execute("UPDATE memory SET text='tampered' WHERE scope='a'")
            with self.assertRaises(ValueError):m.rows("a")
    def test_learning(self):
        r=Router();self.assertEqual(score(r),0);r.fit(TRAIN);self.assertEqual(score(r),len(TEST));r.fit(TRAIN);self.assertEqual(len(r.examples),len(TRAIN));self.assertIsNone(r.predict("unrecognized"))
    def test_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);m=Memory(p/"db")
            for _,t,s in DOCUMENTS:m.put("nexus",t,s,1)
            r=Router();r.fit(TRAIN);cp=p/"cp";checkpoint(cp,m,r);a=filehash(cp/"manifest.json")
            self.assertEqual(restore(cp,a)["examples"],12)
            (cp/"router.json").write_text("{}")
            with self.assertRaises(ValueError):restore(cp,a)
    def test_missing_dependency(self):
        plan=[task("bad","temperature",celsius=-500),task("check","threshold",value=ref("bad","kelvin"),limit=0)]
        self.assertEqual(execute(plan)["counts"],{"done":0,"rejected":1,"blocked":0,"skipped":1})

def qualify(out):
    out.mkdir(parents=True,exist_ok=False)
    suite=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not suite.wasSuccessful():raise SystemExit(1)
    m=Memory(out/"work.sqlite")
    for _,t,s in DOCUMENTS:m.put("nexus",t,s,1)
    m.put("other","archive","out-of-scope",1)
    lexical=hit_rate(m,False);semantic=hit_rate(m,True)
    # Explicit retrieval feeds evidence, not instructions, into a N03 worker.
    recalled=m.search("nexus","recall",1)[0]
    recalled_run=execute([task("recalled","digest",text=recalled["text"])])
    assert recalled_run["verification"]["results"]["recalled"]["sha256"]==hashlib.sha256(recalled["text"].encode()).hexdigest()
    r=Router();before=score(r);r.fit(TRAIN);after=score(r)
    # Run a task the trained router selected, but the operator supplies explicit typed payload.
    selected=r.predict("median of observations");assert selected=="descriptive"
    learned=execute([task("learned",selected,values=[1,3,5])])
    assert learned["verification"]["results"]["learned"]["median"]==3
    cp=out/"checkpoint";checkpoint(cp,m,r);anchor=filehash(cp/"manifest.json")
    # A clean directory and new interpreter, no shared working database.
    with tempfile.TemporaryDirectory() as tmp:
        fresh=Path(tmp)/"checkpoint";shutil.copytree(cp,fresh)
        p=subprocess.run([sys.executable,str(HERE/"qualify.py"),"restore",str(fresh),"--anchor",anchor],cwd=tmp,capture_output=True,text=True,check=True,timeout=30)
        restored=json.loads(p.stdout)
    assert restored==restore(cp,anchor)
    assert semantic==len(QUERIES) and after==len(TEST)
    bench={}
    for kind in (False,True):
        times=[ms(lambda:hit_rate(m,kind))[0] for _ in range(7)]
        bench["semantic" if kind else "lexical"]={"ms":times,"median_ms":statistics.median(times)}
    worker_times={}
    for workers in (1,2,3,4):
        samples=[]
        for _ in range(3):
            dur,value=ms(lambda:execute(PLAN,workers))
            assert value["verification"]["results"]==EXPECTED
            samples.append(dur)
        worker_times[str(workers)]={"ms":samples,"median_ms":statistics.median(samples)}
    proof=execute(PLAN,3)
    (out/"cooperative.json").write_text(json.dumps(proof,indent=2))
    evidence={"tests":suite.testsRun,"memory":{"records":len(m.rows("nexus")),"lexical_top1":lexical,"semantic_top1":semantic,"queries":len(QUERIES),"type":"hand-curated concept vectors; synthetic alias fixture","retrieved_worker_verified":True},"learning":{"before":before,"after":after,"held_out":len(TEST),"examples":len(TRAIN),"selected_worker":selected},"restoration":{"fresh_process":True,"different_directory":True,"cross_conversation":False,"manifest_sha256":anchor,"result":restored},"benchmarks":{"retrieval":bench,"workers":worker_times},"cooperative":{"done":proof["counts"]["done"],"waves":proof["waves"],"ledger_verified":proof["verification"]["verified"]}}
    (out/"evidence.json").write_text(json.dumps(evidence,indent=2))
    print(json.dumps(evidence,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("command",choices=["qualify","restore"]);p.add_argument("path",type=Path);p.add_argument("--anchor");a=p.parse_args()
    if a.command=="restore":print(json.dumps(restore(a.path,a.anchor)))
    else:qualify(a.path)
