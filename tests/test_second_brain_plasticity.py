import tempfile,unittest,uuid,time
from contextlib import closing
from pathlib import Path
from neural_mesh.second_brain import initialize
from neural_mesh.second_brain.maintenance import writer
from neural_mesh.second_brain.experience import append_batch
from neural_mesh.second_brain.plasticity import active,pending,promote
class PlasticityTest(unittest.TestCase):
    def test_reflection_restore_and_checkpoint_history(self):
        with tempfile.TemporaryDirectory() as d:
            p=str(Path(d)/'brain.sqlite3');initialize(p)
            with closing(writer(p)) as db, db:
                db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",("nm","123","NeuralMesh","public","main",None,0,"https://example.invalid","test","now"))
            rid=str(uuid.uuid4())
            refl={'version':2,'independent':'pass','assisted':'pass','quality':'accepted','verifiedOutcome':True,'groups':[[{'edge':'evidence:coding:04<-reasoning:08','hit':False,'strength':.8},{'edge':'evidence:coding:04<-reasoning:09','hit':True,'strength':.7}]]}
            x={'schema':'neuralmesh-experience-v1','id':rid,'occurredAt':int(time.time()*1000),'origin':'mesh','role':'generation','status':'completed','question':'Synthetic fixture','answer':'Synthetic answer','reflection':refl}
            a={'artifact':'501','experience':x}
            self.assertEqual(append_batch(p,[a])['inserted'],1)
            self.assertEqual(append_batch(p,[a])['duplicate'],1)
            old={'artifact':'502','experience':dict(x,id=str(uuid.uuid4()),reflection={k:(1 if k=='version' else v) for k,v in refl.items() if k!='verifiedOutcome'})}
            self.assertEqual(append_batch(p,[old])['inserted'],1)
            self.assertEqual(pending(p),[{'id':rid,'reflection':refl}]);self.assertIsNone(active(p))
            w={'sha256':'a'*64,'payload':{'version':1,'parent':'b'*64,'stats':{},'evaluated':[rid],'metrics':None}}
            self.assertTrue(promote(p,w));self.assertEqual(active(p),w);self.assertEqual(pending(p),[])
            with self.assertRaises(ValueError):promote(p,{'sha256':'c'*64,'payload':dict(w['payload'],parent='d'*64)})
