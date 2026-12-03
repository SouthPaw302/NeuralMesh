import tempfile, unittest, os, sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from neural_mesh.second_brain import initialize,check
from neural_mesh.second_brain.maintenance import remember,store_vectors,rows_for_embedding,graph,writer,knowledge,source,relation

class MaintenanceTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=str(Path(self.tmp.name)/"brain.sqlite3");initialize(self.db)
        with closing(writer(self.db)) as d, d:
            d.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",("nm","123","NeuralMesh","public","main",None,0,"https://example.invalid","test","now"))
    def tearDown(self): self.tmp.cleanup()
    def test_memory_retry_across_runs_and_conflict(self):
        with patch.dict(os.environ,{"GITHUB_RUN_ID":"1"}):
            k=remember(self.db,"test-id","owner test","episodic")
        with patch.dict(os.environ,{"GITHUB_RUN_ID":"2"}):
            self.assertEqual(k,remember(self.db,"test-id","owner test","episodic"))
            with self.assertRaises(ValueError): remember(self.db,"test-id","different","episodic")
        self.assertEqual(check(self.db)["memories"],1)
        self.assertEqual(check(self.db)["knowledge"],1)
        self.assertEqual(len(rows_for_embedding(self.db)),1)
        with self.assertRaises(ValueError):store_vectors(self.db,[{"id":k,"vector":[0]*384}])
        store_vectors(self.db,[{"id":k,"vector":[1]+[0]*383}])
        self.assertEqual(rows_for_embedding(self.db),[])
    def test_graph_edges_are_grounded(self):
        with closing(writer(self.db)) as d, d:
            s=source(d,"nm","test","https://example.invalid/a","abcdef")
            a=knowledge(d,"nm",s,"architecture","A","Source","documented")
            b=knowledge(d,"nm",s,"model","B","Model","source-present")
            relation(d,a,b,"supports","test")
        g=graph(self.db);self.assertEqual(len(g["nodes"]),2);self.assertEqual(len(g["edges"]),1)
