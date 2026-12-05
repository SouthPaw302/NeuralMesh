import json,tempfile,unittest
from contextlib import closing
from pathlib import Path
from neural_mesh.second_brain import initialize,check,search
from neural_mesh.second_brain.maintenance import knowledge,remember,source,writer,store_vectors
from neural_mesh.second_brain.experience import append_batch,correct_episode,known_artifacts,missing_vectors
from neural_mesh.second_brain.private_query import SELF_SOURCE,candidates
class ExperienceTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=str(Path(self.tmp.name)/"brain.sqlite3");initialize(self.db)
        with closing(writer(self.db)) as d, d:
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

    def test_factual_retrieval_resolves_scope_authority_and_revision_first(self):
        episode=dict(self.experience(), question='Calibration', status='rejected')
        append_batch(self.db,[{'artifact':'101','experience':episode}])
        owner=remember(self.db,'calibration-owner','Owner calibration rule')
        with closing(writer(self.db)) as db, db:
            db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",('other','456','Other Project','private','main',None,0,'https://example.invalid','test','now'))
            other=source(db,'other','Other source','private:other','one','drive','private')
            other_id=knowledge(db,'other',other,'architecture','Calibration other project','Other calibration','manual-review')
            old=source(db,'nm','Old source',SELF_SOURCE+'old/docs/calibration.md','old')
            current=source(db,'nm','Current source',SELF_SOURCE+'new/docs/calibration.md','new')
            db.execute("INSERT INTO metadata VALUES(?,?)",('self-file:docs/calibration.md',json.dumps({'source':current})))
            old_id=knowledge(db,'nm',old,'architecture','Calibration old','Older calibration','documented')
            current_id=knowledge(db,'nm',current,'architecture','Calibration current','Current calibration','documented')
            world=source(db,'nm','Reviewed independent reference','private:reference','one','drive','private')
            general=knowledge(db,'nm',world,'general','Calibration reference','Reviewed calibration','manual-review')
            knowledge(db,'nm',world,'general','Calibration provisional','Provisional calibration','documented')
            superseded=knowledge(db,'nm',current,'architecture','Calibration superseded','Old fact','manual-review')
            db.execute('UPDATE knowledge SET supersedes=? WHERE id=?',(superseded,current_id))
        store_vectors(self.db,[{'id':i,'vector':[1]+[0]*383} for i in (old_id,superseded,other_id)])
        evidence=candidates(self.db,'calibration',purpose='evidence',vector=[1]+[0]*383)['records']
        self.assertEqual({r['id'] for r in evidence},{owner,current_id,general})
        self.assertEqual([r['id'] for r in candidates(self.db,'calibration',purpose='general')['records']],[general])
        self.assertEqual([r['id'] for r in candidates(self.db,'calibration',purpose='development',project_name='Other Project')['records']],[other_id])
        archived=candidates(self.db,'calibration',purpose='history')['records']
        self.assertEqual(len(archived),1)
        self.assertIn('rejected',archived[0]['body'])
        self.assertEqual(missing_vectors(self.db),[])

    def test_vector_retrieval_survives_the_previous_record_cutoff(self):
        with closing(writer(self.db)) as db, db:
            revision=source(db,'nm','Fixture source','private:fixture','one','drive','private')
            target=knowledge(db,'nm',revision,'architecture','Automobile','A yellow automobile','documented')
            for i in range(512):
                knowledge(db,'nm',revision,'architecture',f'Inventory {i}','An inventory entry','documented')
        store_vectors(self.db,[{'id':target,'vector':[1]+[0]*383}])
        hit=candidates(self.db,'car colour',purpose='development',vector=[1]+[0]*383)['records']
        self.assertEqual([r['id'] for r in hit],[target])
        self.assertFalse(hit[0]['lexical'])

    def test_owner_correction_teaches_a_related_query_and_preserves_the_failed_turn(self):
        episode = dict(self.experience(), question='Why does metal feel colder than wood?',
                       answer='The metal itself has a lower starting temperature.', status='rejected')
        append_batch(self.db, [{'artifact': '105', 'experience': episode}])
        request_id = '01234567-0123-4123-8123-0123456789ae'
        corrected = 'Metal conducts thermal energy away from the hand more rapidly than wood.'
        vec = [1] + [0] * 383
        self.assertEqual(candidates(self.db, 'Why do equal-temperature railings feel different?', purpose='memory', vector=vec)['records'], [])
        with self.assertRaises(ValueError):
            correct_episode(self.db, rid=request_id, episode=request_id, text=corrected)
        first = correct_episode(self.db, rid=request_id, episode=episode['id'], text=corrected)
        self.assertEqual(correct_episode(self.db, rid=request_id, episode=episode['id'], text=corrected), first)
        with self.assertRaises(ValueError):
            correct_episode(self.db, rid=request_id, episode=episode['id'], text='Conflicting receipt')
        store_vectors(self.db,[{'id':first['id'],'vector':vec}])
        hit, = candidates(self.db, 'Why do equal-temperature railings feel different?', purpose='memory', vector=vec)['records']
        self.assertEqual((hit['body'], hit['category'], hit['locator']), (corrected, 'reviewed-lesson', 'private:experience:'+episode['id']))
        self.assertFalse(hit['lexical'])
        revised = correct_episode(self.db, rid='01234567-0123-4123-8123-0123456789af', episode=episode['id'],
                                  text='Thermal contact with metal drains heat faster, even at the same temperature.')
        self.assertEqual([r['id'] for r in candidates(self.db,'thermal',purpose='memory',vector=vec)['records']],[revised['id']])
        self.assertIn(episode['answer'],candidates(self.db,'wood',purpose='history')['records'][0]['body'])

    def test_conversation_never_reads_development_or_personal_archives(self):
        vec=[1]+[0]*383
        personal=remember(self.db,'owner-secret','Ice origin personal fact')
        with closing(writer(self.db)) as db, db:
            dev=source(db,'nm','Development notes',SELF_SOURCE+'v1/docs/ice.md','v1')
            archive=knowledge(db,'nm',dev,'architecture','Ice origin','Development canary','documented')
            mislabeled=knowledge(db,'nm',dev,'general','Ice origin','Mislabeled development canary','manual-review')
            general_source=source(db,'nm','Reviewed chemistry','private:science','v1','drive','private')
            general=knowledge(db,'nm',general_source,'general','Ice origin','Reviewed water reference','manual-review')
        store_vectors(self.db,[{'id':i,'vector':vec} for i in (archive,mislabeled,general,personal)])
        self.assertEqual({r['id'] for r in candidates(self.db,'ice origin',vector=vec)['records']},{general})
        self.assertIn(archive,{r['id'] for r in candidates(self.db,'ice origin',purpose='development',vector=vec)['records']})
        self.assertEqual({r['id'] for r in candidates(self.db,'ice origin',purpose='memory',vector=vec)['records']},{personal})
        self.assertEqual({r['id'] for r in candidates(self.db,'ice origin',purpose='reference',vector=vec)['records']},{general,personal})
