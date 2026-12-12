import tempfile,unittest,json
from pathlib import Path
from contextlib import closing
from neural_mesh.second_brain import initialize,check
from neural_mesh.second_brain.maintenance import writer,source,knowledge
from neural_mesh.rae import Task,Config,PublicBrain,execute,check_receipt

def seed(path):
    initialize(path)
    with closing(writer(path)) as db,db:
        for p in ("rae","other"):
            db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",(p,p,"NeuralMesh" if p=="rae" else "Other","public","main",None,0,"https://example.invalid","test","now"))
        for p,scope,confidence,body in [
          ("rae","public","verified-run","Calibration reference: 17 units."),
          ("rae","private","manual-review","Calibration private record: exclude."),
          ("rae","public","unverified","Calibration unverified guess: exclude."),
          ("other","public","verified-run","Calibration other project: exclude.")]:
            sid=source(db,p,"Synthetic fixture","https://example.invalid/"+p+"/"+scope+"/"+confidence,"fixture-v1","git",scope)
            knowledge(db,p,sid,"experiment","Calibration",body,confidence)
    return PublicBrain(path,"rae")

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/"fixture.sqlite3"
        self.brain=seed(self.path); self.task=Task("fixture-1","What is the calibration reference?","calibration")
        self.calls=[]
    def tearDown(self):self.tmp.cleanup()
    def model(self,s,u):
        self.calls.append((s,json.loads(u)))
        return {"output":"Synthetic result, not verified truth.","tokens":8}
    def test_config_allowlist_and_stability(self):
        a=Config("none","full","direct")
        self.assertEqual(a.fingerprint,Config("none","full","direct").fingerprint)
        self.assertNotEqual(a.fingerprint,Config("none","bounded","direct").fingerprint)
        for x in (("dynamic","full","direct"),("none","shell","direct"),("none","full","import")):
            with self.assertRaises(ValueError):Config(*x)
    def test_public_project_confidence_filter(self):
        before=check(self.path)
        receipt=execute(self.task,Config("public-brain","bounded","evidence"),self.model,self.brain)
        ev=self.calls[0][1]["retrieved_evidence"]
        self.assertEqual(len(ev),1);self.assertEqual(ev[0]["body"],"Calibration reference: 17 units.")
        self.assertEqual(len(receipt["evidence_ids"]),1)
        self.assertEqual(check(self.path),before)
    def test_none_retrieval(self):
        a=Config("none","full","direct")
        receipt=execute(self.task,a,self.model,self.brain)
        self.assertEqual(receipt["evidence_ids"],[])
        self.assertEqual(self.calls[0][1]["task"],self.task.text)
        self.assertTrue(check_receipt(self.task,a,receipt))
    def test_reject_missing_adapter(self):
        with self.assertRaises(ValueError):execute(self.task,Config("public-brain","full","direct"),self.model)
    def test_bad_model_receipt(self):
        for value in ({},{"output":"","tokens":1},{"output":"x","tokens":0},{"output":"x","tokens":True}):
            with self.assertRaises(ValueError):execute(self.task,Config("none","full","direct"),lambda *_:value)
    def test_tamper_receipt(self):
        c=Config("none","full","direct");r=execute(self.task,c,self.model)
        for k,v in (("output","forged"),("semantic_qualification","pass"),("config_sha256","bad")):
            with self.assertRaises(ValueError):check_receipt(self.task,c,dict(r,**{k:v}))
    def test_task_validation(self):
        for x in (Task,):
            with self.assertRaises(ValueError):x("../escape","valid","q")
            with self.assertRaises(ValueError):x("valid","","q")
    def test_task_not_truncated(self):
        t=Task("long","a"*5500,"calibration")
        execute(t,Config("public-brain","bounded","evidence"),self.model,self.brain)
        self.assertEqual(self.calls[-1][1]["task"],t.text)

if __name__=="__main__":unittest.main()
