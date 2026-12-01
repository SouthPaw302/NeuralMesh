import tempfile,unittest
from pathlib import Path
from neural_mesh.second_brain import initialize,check,search
from neural_mesh.second_brain.maintenance import writer,store_vectors
from neural_mesh.second_brain.experience import append_batch,known_artifacts,missing_vectors
class ExperienceTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=str(Path(self.tmp.name)/"brain.sqlite3");initialize(self.db)
        with writer(self.db) as d:
            d.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",("nm","123","NeuralMesh","public","main",None,0,"https://example.invalid","test","now"))
    def tearDown(self):self.tmp.cleanup()
    def experience(self,id='01234567-0123-4123-8123-0123456789ab',answer='432'):
        return {'schema':'neuralmesh-experience-v1','id':id,'occurredAt':1733000000000,'origin':'browser','role':'arithmetic','status':'completed','question':'How many blue marbles?','answer':answer}
    def test_replay_and_distinct_artifact_idempotence(self):
        a={'artifact':'101','experience':self.experience()}
        self.assertEqual(append_batch(self.db,[a])['inserted'],1)
        self.assertEqual(append_batch(self.db,[a,dict(a,artifact='102')])['duplicate'],2)
        self.assertEqual(known_artifacts(self.db),['101','102'])
        self.assertEqual(check(self.db)['memories'],1)
        hit=search(self.db,'blue marbles')[0];self.assertEqual(hit['scope'],'private');self.assertEqual(hit['confidence'],'unverified')
        self.assertIn('432',hit['body']);rows=missing_vectors(self.db);self.assertEqual(len(rows),1)
        store_vectors(self.db,[{'id':rows[0]['id'],'vector':[1]+[0]*383}]);self.assertEqual(missing_vectors(self.db),[])
    def test_conflicts_do_not_block_valid_experience(self):
        a={'artifact':'101','experience':self.experience()};append_batch(self.db,[a])
        conflict={'artifact':'102','experience':self.experience(answer='different')}
        bad={'artifact':'103','experience':self.experience('01234567-0123-4123-8123-0123456789ac','password: forbidden')}
        good={'artifact':'104','experience':self.experience('01234567-0123-4123-8123-0123456789ad','another answer')}
        stats=append_batch(self.db,[conflict,bad,good]);self.assertEqual((stats['rejected'],stats['inserted']),(2,1))
        self.assertEqual(known_artifacts(self.db),['101','104']);self.assertEqual(check(self.db)['memories'],2)
