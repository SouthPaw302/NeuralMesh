import json,pathlib,sqlite3,tempfile,unittest
from step9 import public_inputs,ROOT,load,build_index,readonly,hybrid,score,block_interval,prepare,check_preparation,numeric_equal
class Step9Tests(unittest.TestCase):
    def test_frozen_corpus_and_benchmark(self):
        rows,qs=public_inputs();gold=load(ROOT/"gold.json");oracle=load(ROOT/"oracle.json")
        self.assertEqual(len(rows),80);self.assertEqual(len(qs),120);self.assertEqual(len(oracle),24)
        self.assertEqual(set(gold),{q["id"] for q in qs});self.assertEqual(sum(2+(q["id"] in oracle) for q in qs),264)
        by_id={r["id"]:r for r in rows}
        for q in qs:
            g=gold[q["id"]]
            if q["kind"]=="answerable":
                r=by_id[g["evidence"]];self.assertEqual(r["family"],q["family"]);self.assertIn(": "+g["answer"]+" ",r["text"])
            else:self.assertEqual(g,{"answer":"UNAVAILABLE","evidence":None})
        self.assertTrue(all(oracle[q]==gold[q]["evidence"] for q in oracle))
    def test_readonly_and_scope(self):
        rows,_=public_inputs()
        with tempfile.TemporaryDirectory() as tmp:
            db=pathlib.Path(tmp)/"index.sqlite";build_index(db,rows);conn=readonly(db)
            try:
                with self.assertRaises(sqlite3.OperationalError):conn.execute("DELETE FROM evidence")
                vectors={r["id"]:[1.0]+[0.0]*383 for r in rows};found=hybrid(conn,"Mercury average bulk density",[1.0]+[0.0]*383,vectors)
                self.assertEqual(len(found),3);self.assertTrue(all(r["scope"]=="public_science" for r in found))
                with self.assertRaises(ValueError):hybrid(conn,"test",[1.0]+[0.0]*383,{**vectors,"private":[1.0]+[0.0]*383})
            finally:conn.close()
            with self.assertRaises(ValueError):build_index(pathlib.Path(tmp)/"bad.sqlite",[dict(rows[0],scope="private")])
    def test_scoring_independent_of_citations_and_strict_abstention(self):
        g={"answer":"5513","evidence":"N03-06"}
        def record(a,c,ids,finish="stop"):return {"text":json.dumps({"answer":a,"citation":c}),"evidence":ids,"finish":finish}
        self.assertTrue(score(record("5,513","N03-06",["N03-06"]),g)["supported"])
        x=score(record("5513","invented",[]),g);self.assertTrue(x["correct"]);self.assertFalse(x["supported"])
        self.assertFalse(score(record("5514","N03-06",["N03-06"]),g)["correct"])
        self.assertFalse(score(record("5513","N03-06",["N03-06"],"length"),g)["correct"])
        self.assertTrue(numeric_equal("0.3301","0.33010"));self.assertFalse(numeric_equal("5513 kg","5513"))
        unavailable={"answer":"UNAVAILABLE","evidence":None}
        self.assertTrue(score(record("UNAVAILABLE","",[]),unavailable)["abstained"])
        self.assertTrue(score(record("UNAVAILABLE","fake",[]),unavailable)["unsupported_output"])
    def test_block_interval(self):self.assertEqual(block_interval({"a":[1,1],"b":[1,1]},n=100),[1.0,1.0])
    def test_prepare_uses_only_public_inputs(self):
        lock=load(ROOT.parents[1]/"embedded"/"verified-model-lock.json")["embedding"]
        def fake(texts):return [[1.0]+[0.0]*383 for _ in texts],lock["repo"]+"@"+lock["revision"]
        with tempfile.TemporaryDirectory() as tmp:
            manifest=prepare(tmp,embed=fake);rows,qs=public_inputs();check_preparation(manifest,rows,qs);self.assertEqual(len(manifest["retrieved"]),120)
if __name__=="__main__":unittest.main()
