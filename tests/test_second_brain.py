import contextlib, hashlib, io, json, sqlite3, tempfile, unittest
from pathlib import Path
from neural_mesh.second_brain import initialize,check,search,restore

class TestSecondBrain(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=Path(self.temp.name)/"brain.sqlite3"
        initialize(self.db)
        with contextlib.closing(sqlite3.connect(self.db)) as c:
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",("demo","1","Demo","private","main",None,0,"https://example.invalid/demo","fixture","2026-11-30"))
            c.execute("INSERT INTO sources VALUES(?,?,?,?,?,?,?,?)",("src","demo","Synthetic source","git","https://example.invalid/source","synthetic","private","2026-11-30"))
            c.execute("INSERT INTO knowledge VALUES(?,?,?,?,?,?,?,?,NULL)",("fact","demo","src","architecture","Memory","Hermes adapter and evidence gate","documented","2026-11-30"))
            c.commit()
    def tearDown(self): self.temp.cleanup()
    def test_query_and_provenance(self):
        self.assertEqual(check(self.db)["knowledge"],1)
        self.assertEqual(search(self.db,"Hermes")[0]["locator"],"https://example.invalid/source")
        self.assertEqual(search(self.db,"Hermes","another"),[])
        self.assertEqual(search(self.db,'Hermes" OR *')[0]["id"],"fact")
        with self.assertRaises(FileExistsError): initialize(self.db)
    def test_drive_restore_mock(self):
        raw=self.db.read_bytes()
        fid="synthetic-file-id"
        meta=json.dumps({"id":fid,"size":str(len(raw)),"md5Checksum":hashlib.md5(raw,usedforsecurity=False).hexdigest()}).encode()
        def opener(req, timeout): return io.BytesIO(raw if "alt=media" in req.full_url else meta)
        dest=Path(self.temp.name)/"restore.sqlite3"
        self.assertEqual(restore(dest,file_id=fid,token="synthetic",opener=opener)["knowledge"],1)
        self.assertEqual(dest.read_bytes(),raw)
        def corrupted(req,timeout): return io.BytesIO(raw[:-1] if "alt=media" in req.full_url else meta)
        with self.assertRaises(ValueError): restore(dest,file_id=fid,token="synthetic",opener=corrupted)
        self.assertEqual(dest.read_bytes(),raw)

if __name__=="__main__": unittest.main()
