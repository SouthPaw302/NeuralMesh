import tempfile,unittest,hashlib,os
from pathlib import Path
from unittest.mock import patch
from local_vault import LocalBlobStore
import manifest
from manifest import pack,restore
class Boundary(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.v=LocalBlobStore(self.root/'vault','alpha');self.source=self.root/'data';self.source.write_bytes(b'hello');self.sha=hashlib.sha256(b'hello').hexdigest();self.v.put(self.source,self.sha)
 def tearDown(self):self.tmp.cleanup()
 def test_digest_trailing_newline(self):
  with self.assertRaises(ValueError):self.v.head(self.sha+'\n')
 def test_project_trailing_newline(self):
  with self.assertRaises(ValueError):LocalBlobStore(self.root/'vault','alpha\n')
 def test_vault_root_ancestor_symlink(self):
  other=self.root/'outside';other.mkdir();(self.root/'link').symlink_to(other,target_is_directory=True)
  with self.assertRaises((ValueError,OSError)):LocalBlobStore(self.root/'link'/'nested','alpha')
  self.assertEqual(list(other.iterdir()),[])
 def test_get_destination_ancestor_symlink(self):
  outside=self.root/'outside';outside.mkdir();(outside/'nested').mkdir();(self.root/'link').symlink_to(outside,target_is_directory=True)
  with self.assertRaises((ValueError,OSError)):self.v.get(self.sha,self.root/'link'/'nested'/'data')
  self.assertEqual(list((outside/'nested').iterdir()),[])
 def test_windows_unsafe_names(self):
  for name in ['NUL','CON.txt','foo:stream','foo.','foo ','x/aux.dat','foo?x']:
   with self.subTest(name=name):
    with self.assertRaises(ValueError):pack(self.v,'0'*64,{name:self.source})
 def test_case_collision(self):
  with self.assertRaises(ValueError):pack(self.v,'0'*64,{'A/foo':self.source,'a/bar':self.source})
 def test_rename_race_no_overwrite(self):
  m=pack(self.v,'0'*64,{'x':self.source});dest=self.root/'restore';orig=os.rename
  def raced(src,dst,*a,**kw):
   if Path(dst)==dest:raced_called[0]=True;dest.mkdir()
   return orig(src,dst,*a,**kw)
  if hasattr(manifest, "_publish_directory"):
   original=manifest._publish_directory
   def attacker(stage,target):
    target.mkdir()
    return original(stage,target)
   with patch("manifest._publish_directory",side_effect=attacker):
    with self.assertRaises(FileExistsError):restore(self.v,m["manifest"],m["sha256"],dest)
   self.assertEqual(list(dest.iterdir()),[])
  else:
   with patch('manifest.os.rename',side_effect=raced):
    with self.assertRaises(FileExistsError):restore(self.v,m['manifest'],m['sha256'],dest)

raced_called=[False]
if __name__=='__main__':unittest.main(verbosity=2)
