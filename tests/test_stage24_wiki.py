import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from neural_mesh.second_brain import initialize, connect
from neural_mesh.second_brain.maintenance import writer, graph
from neural_mesh.second_brain.wiki import ingest, historical, current_exact, missing_vectors, verify
from neural_mesh.second_brain.private_query import candidates

class WikiTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"brain.sqlite3"
        initialize(self.path)
        with closing(writer(self.path)) as db, db:
            db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",("p","repo","NeuralMesh","public","main","a"*40,1,"https://github.com/SouthPaw302/NeuralMesh","test","2026-12-06"))
        self.assertEqual(ingest(self.path,commit="a"*40),11)
    def test_versions_scope_and_idempotency(self):
        self.assertEqual(ingest(self.path,commit="b"*40),11)
        self.assertIn("earlier local Studio",historical(self.path,"cabin@v1")["body"])
        self.assertIn("hosted cabin",current_exact(self.path,"cabin")["body"])
        self.assertIsNone(historical(self.path,"cabin@v99"))
        self.assertIsNone(current_exact(self.path,"missing"))
        rows=candidates(self.path,"cabin",purpose="wiki")["records"]
        self.assertTrue(rows)
        self.assertTrue(all(row["category"]=="wiki" for row in rows))
        self.assertTrue(all(not row["locator"].endswith("cabin-v1.md") for row in rows))
        self.assertEqual(candidates(self.path,"cabin",purpose="general")["records"],[])
        self.assertEqual(candidates(self.path,"zqxvnonexistent",purpose="wiki")["records"],[])
        with connect(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM knowledge WHERE kind='wiki-page'").fetchone()[0],12)
            self.assertGreater(db.execute("SELECT count(*) FROM relationships WHERE relation='wiki-link'").fetchone()[0],20)
        g=graph(self.path)
        self.assertEqual(sum(n['kind']=='wiki-page' for n in g['nodes']),11)
        self.assertGreater(sum(e['relation']=='wiki-link' for e in g['edges']),20)
        self.assertEqual(len(missing_vectors(self.path)),12)
        with self.assertRaises(ValueError):verify(self.path)
