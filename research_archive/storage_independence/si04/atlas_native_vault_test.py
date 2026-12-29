"""Atlas independent SI04 qualification against real pinned Nexus catalog fixtures."""
import json, hashlib, os, sys, tempfile, threading, unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from local_vault import LocalBlobStore
from manifest import pack,restore
from catalog import Catalog
from experiments import verify

HERE=Path(__file__).resolve().parent
fixture=HERE/'native-fixture'
anchor=json.loads((fixture/'catalog-qualification/report.json').read_text())['anchor']
native=Catalog(fixture/'brain','si04-fixture')
record=native.verify_model(anchor)
source=native.lab.store/anchor
class Independent(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  self.v=LocalBlobStore(self.root/'vault','si04-fixture')
  self.data=self.root/'input';self.data.write_bytes(b'Atlas qualification bytes '*10000)
  self.sha=hashlib.sha256(self.data.read_bytes()).hexdigest()
 def tearDown(self):self.tmp.cleanup()
 def test_native_catalog_artifact_exact_roundtrip(self):
  files={p.relative_to(source).as_posix():p for p in source.rglob('*') if p.is_file()}
  bundle=pack(self.v,anchor,files);dst=self.root/'restored'
  restore(self.v,bundle['manifest'],bundle['sha256'],dst)
  self.assertEqual(verify(dst,anchor),record['manifest'])
  for name,path in files.items():self.assertEqual((dst/name).read_bytes(),path.read_bytes())
 def test_concurrent_duplicate_put(self):
  with ThreadPoolExecutor(max_workers=8) as pool:
   result=list(pool.map(lambda _:LocalBlobStore(self.root/'vault','si04-fixture').put(self.data,self.sha), range(24)))
  self.assertEqual(len({r['sha256'] for r in result}),1);self.assertEqual(len(self.v.list()),1);self.assertTrue(self.v.verify(self.sha))
 def test_wrong_hash_leaves_empty(self):
  with self.assertRaises((ValueError,OSError)):self.v.put(self.data,'0'*64)
  self.assertEqual(self.v.list(),[])
 def test_get_does_not_overwrite(self):
  self.v.put(self.data,self.sha);dst=self.root/'existing';dst.write_bytes(b'keep')
  with self.assertRaises((ValueError,OSError)):self.v.get(self.sha,dst)
  self.assertEqual(dst.read_bytes(),b'keep')
 def test_project_isolation(self):
  self.v.put(self.data,self.sha);other=LocalBlobStore(self.root/'vault','other')
  self.assertIsNone(other.head(self.sha));self.assertFalse(other.verify(self.sha))
 def test_invalid_project_and_digest(self):
  with self.assertRaises((ValueError,OSError)):LocalBlobStore(self.root/'vault','../escape')
  for bad in ['../escape','A'*64,'../'+'0'*61]:
   with self.assertRaises((ValueError,OSError)):self.v.head(bad)
 def test_tamper_existing_blob(self):
  self.v.put(self.data,self.sha)
  matches=[p for p in (self.root/'vault').rglob('*') if p.is_file() and p.name==self.sha]
  self.assertEqual(len(matches),1)
  matches[0].write_bytes(b'bad')
  self.assertFalse(self.v.verify(self.sha))
  with self.assertRaises((ValueError,OSError)):self.v.put(self.data,self.sha)
  dst=self.root/'corrupt-restored'
  with self.assertRaises((ValueError,OSError)):self.v.get(self.sha,dst)
  self.assertFalse(dst.exists())
 def test_manifest_hash_invalid(self):
  bundle=pack(self.v,anchor,{'x':self.data});dst=self.root/'restore'
  with self.assertRaises((ValueError,OSError)):restore(self.v,bundle['manifest'],'0'*64,dst)
  self.assertFalse(dst.exists())
 def test_bad_logical_filename(self):
  for path in ['../outside','/absolute','a/../../outside','a\\b','C:/bad']:
   with self.subTest(path=path):
    with self.assertRaises((ValueError,OSError)):pack(self.v,anchor,{path:self.data})
 def test_symlink_project_rejected(self):
  if not hasattr(os,'symlink'):self.skipTest('symlink unavailable')
  other=self.root/'outside';other.mkdir();(self.root/'vault'/'evil').symlink_to(other,target_is_directory=True)
  with self.assertRaises((ValueError,OSError)):LocalBlobStore(self.root/'vault','evil').put(self.data)
  self.assertEqual(list(other.iterdir()),[])
if __name__=='__main__':unittest.main(verbosity=2)
