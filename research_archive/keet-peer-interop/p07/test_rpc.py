import subprocess,sys,unittest
from jsonl_rpc import DaemonRPC
# This deterministic synthetic child simulates documented JSONL, NOT Keet.
CODE="""import json,sys
for line in sys.stdin:
 q=json.loads(line);print(json.dumps({'id':q['id'],'type':q['cmd'],'args':q['args']}),flush=True)
"""
class Tests(unittest.TestCase):
 def test_persistent_subprocess(self):
  p=subprocess.Popen([sys.executable,'-u','-c',CODE],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
  r=DaemonRPC(p,timeout=2)
  try:
   a=r('current',{});b=r('send',{'text':'fixture'});c=r('messages',{'limit':30})
   self.assertEqual([a['type'],b['type'],c['type']],['current','send','messages'])
   with self.assertRaises(ValueError):r('use',{'roomId':'other'})
  finally:
   r.close();p.terminate();p.wait(timeout=3);p.stdin.close();p.stdout.close()
if __name__=='__main__':unittest.main()
