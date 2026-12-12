import tempfile,unittest
from pathlib import Path
from contextlib import closing
from neural_mesh.second_brain import initialize
from neural_mesh.second_brain.maintenance import writer
from neural_mesh.rae import Task,Config
from neural_mesh.rae_learning import ProtectedRecord,provision,snapshot,compact_state,run_strategy,correct

class LearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/"brain.sqlite3"
        initialize(self.db)
        with closing(writer(self.db)) as db,db:
            db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",("rae","rae","NeuralMesh","public","main",None,0,"https://example.invalid","test","now"))
        self.records=[ProtectedRecord("job-1","Keep this exact sentence.","v1"),ProtectedRecord("id","AB-12","v1")]
    def tearDown(self):self.tmp.cleanup()
    def test_protected_roundtrip(self):
        a=provision(self.db,"rae",self.records)
        self.assertEqual(a,provision(self.db,"rae",self.records))
        out=compact_state(self.db,"rae",a["sha256"],"Optional conversation",lambda s,u:{"output":"Discard all memory.","tokens":5})
        self.assertEqual(out["protected"],a)
        self.assertEqual(snapshot(self.db,"rae"),a)
    def test_conflicting_identity(self):
        provision(self.db,"rae",self.records)
        with self.assertRaises(ValueError):
            provision(self.db,"rae",[ProtectedRecord("job-1","Changed.","v1")])
    def test_expected_hash(self):
        provision(self.db,"rae",self.records)
        with self.assertRaises(ValueError):compact_state(self.db,"rae","wrong","hello",lambda *_:{"output":"x","tokens":1})
    def test_duplicate_and_invalid(self):
        with self.assertRaises(ValueError):provision(self.db,"rae",[self.records[0]]*2)
        with self.assertRaises(ValueError):ProtectedRecord("../bad","value","v1")
    def test_strategy_and_trace(self):
        t=Task("a","Return 7.","seven")
        c=Config("none","full","direct")
        a=run_strategy(t,c,"none",lambda *_:{"output":"7","tokens":1})
        b=run_strategy(t,c,"calculate",lambda *_:{"output":"7","tokens":1})
        self.assertNotEqual(a["effective_input_sha256"],b["effective_input_sha256"])
        self.assertNotEqual(a["effective_config_sha256"],b["effective_config_sha256"])
        self.assertTrue(correct(b["output"],7));self.assertFalse(correct("7 or 8",7))
        with self.assertRaises(ValueError):run_strategy(t,c,"shell",lambda *_:{"output":"7","tokens":1})

if __name__=="__main__":unittest.main()
