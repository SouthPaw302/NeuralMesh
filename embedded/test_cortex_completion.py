import unittest
from cortex_completion import complete
class CompletionTests(unittest.TestCase):
    def stub(self,finishes):
        calls=[]
        def request(path,body,timeout):
            calls.append(body)
            finish=finishes[len(calls)-1]
            if finish=='error':raise RuntimeError("private exception")
            return {'choices':[{'message':{'content':'public fixture '+str(len(calls))},'finish_reason':finish}], 'usage':{'completion_tokens':12}}
        return request,calls
    def test_original_structured_protocol_unchanged(self):
        req,calls=self.stub(['length'])
        out=complete(req,'question','system')
        self.assertEqual(len(calls),1);self.assertEqual(calls[0]['max_tokens'],384);self.assertEqual(calls[0]['messages'][0]['content'],'system');self.assertEqual(out['finish'],'length')
    def test_simple_complete_stops(self):
        req,calls=self.stub(['stop'])
        out=complete(req,'question','system',384)
        self.assertEqual(len(calls),1);self.assertEqual(out['finish'],'stop')
    def test_truncation_retries_once_without_splicing(self):
        req,calls=self.stub(['length','stop'])
        out=complete(req,'question','system',768)
        self.assertEqual([c['max_tokens'] for c in calls],[768,1024]);self.assertEqual(out['text'],'public fixture 2')
        self.assertEqual(calls[1]['messages'][1]['content'],'question')
        self.assertNotIn('public fixture',str(out['attempts']))
    def test_second_truncation_remains_rejected(self):
        req,calls=self.stub(['length','length'])
        out=complete(req,'question','system',384)
        self.assertEqual([c['max_tokens'] for c in calls],[384,768]);self.assertEqual(out['finish'],'length')
    def test_failed_retry_keeps_truncated_status_without_exception_text(self):
        req,calls=self.stub(['length','error'])
        out=complete(req,'question','system',384)
        self.assertEqual(out['finish'],'length');self.assertEqual(out['attempts'][-1]['finish'],'error');self.assertNotIn('private exception',str(out))
    def test_invalid_budget_rejected(self):
        req,calls=self.stub([])
        with self.assertRaises(ValueError):complete(req,'question','system',9000)
        self.assertEqual(calls,[])
    def test_analytical_stop_with_unfinished_sentence_retries_once(self):
        calls=[]
        unfinished='Pooling the queues lets free agents take the next pending ticket when workload changes, but there is also'
        finished='Pooling queues lets free agents take the next pending ticket. Dedicated queues preserve specialist capacity.'
        def request(path,body,timeout):
            calls.append(body)
            return {'choices':[{'message':{'content':unfinished if len(calls)==1 else finished},'finish_reason':'stop'}]}
        out=complete(request,'compare queues','system',384,recover_unfinished=True)
        self.assertEqual(out['text'],finished)
        self.assertEqual([c['max_tokens'] for c in calls],[384,768])
        self.assertIn('unfinished sentence',calls[1]['messages'][0]['content'])
        calls.clear()
        self.assertEqual(complete(request,'compare queues','system',384)['text'],unfinished)
        self.assertEqual(len(calls),1)
if __name__=='__main__':unittest.main()
