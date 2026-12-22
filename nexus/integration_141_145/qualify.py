"""Qualify Nexus experiment execution, not mesh intelligence."""
import argparse,json,shutil,sys,tempfile,time
from pathlib import Path
from experiments import ExperimentLab,verify,sha_file,fingerprint,canonical
from backends import calibration,language_adapter
from lab_runtime import install,snapshot,restore
def spec(job,backend,path,*,parents=(),ram=1024**2,disk=10*1024**2,domain='math'):
    return dict(id=job,backend=backend,input=sha_file(path),parents=list(parents),domain=domain,ram_bytes=ram,disk_bytes=disk)
def local(root,project,out):
    out.mkdir(parents=True,exist_ok=False)
    lab=ExperimentLab(root,project,{'calibration':calibration,'failure':lambda *_:(_ for _ in ()).throw(RuntimeError('test failure'))})
    p=out/'data.json';p.write_bytes(canonical({'train':[[v,2.5*v+.75] for v in [-2,-1.5,-.5,0,.5,1.5,2]],'holdout':[[v,2.5*v+.75] for v in [-1.75,-.75,.25,1.75]]}))
    s=spec('I141-calibration','calibration',p)
    assert lab.submit(s);assert not lab.submit(s)
    try:lab.submit({**s,'domain':'science'});raise AssertionError('conflict accepted')
    except ValueError:pass
    try:lab.submit({**s,'id':'unregistered','backend':'arbitrary-command'});raise AssertionError('unregistered accepted')
    except ValueError:pass
    bad=out/'bad.json';bad.write_text('{}')
    try:lab.run(s['id'],bad);raise AssertionError('tampered input accepted')
    except ValueError:pass
    rec=lab.run(s['id'],p);assert rec['result']['after_mse']<1e-12;assert lab.verify_job(s['id'])==rec
    try:lab.run(s['id'],p);raise AssertionError('duplicate run')
    except ValueError:pass
    capacity=spec('I142-capacity','calibration',p,ram=16*1024**3)
    lab.submit(capacity);admission=lab.preflight(capacity['id'],p)
    if not admission['admitted']:assert lab.run(capacity['id'],p)==admission and lab.status(capacity['id'])['state']=='queued'
    fail=spec('I143-failure','failure',p);lab.submit(fail)
    try:lab.run(fail['id'],p);raise AssertionError('failed handler accepted')
    except RuntimeError:pass
    assert lab.status(fail['id'])['state']=='failed'
    try:lab.verify_job(fail['id']);raise AssertionError('failure receipt accepted')
    except ValueError:pass
    # Snapshot existing Brain ledger and separately copy immutable artifact. Both must agree.
    snap=snapshot(root,project,out/'snapshots')
    newroot=out/'restored';restored=restore(snap['path'],snap['anchor'],newroot)
    copy=ExperimentLab(newroot,project,{'calibration':calibration})
    shutil.copytree(lab.store/rec['anchor'],copy.store/rec['anchor'])
    assert copy.verify_job(s['id'])==rec
    asset=copy.store/rec['anchor']/'model.npz';original=asset.read_bytes();asset.write_bytes(original+b'tamper')
    try:copy.verify_job(s['id']);raise AssertionError('tamper accepted')
    except ValueError:pass
    asset.write_bytes(original);assert copy.verify_job(s['id'])==rec
    report={'native_receipt':rec,'snapshot':snap,'backend':'existing Nexus Brain and durable SQLite ledger with registered experiment extension','admission':admission,'checks':['idempotent submit','conflicting ID rejected','unregistered backend rejected','tampered input rejected','real training update','duplicate run rejected','capacity preflight','failed backend recorded','failed receipt rejected','exact project/experiment restore','tampered artifact rejected','restored artifact reverified'],'physical_pc':'not connected','gpu':'not verified','remote':'pending','scope':'new execution lifecycle, no mesh benchmark'}
    (out/'report.json').write_bytes(canonical(report));print(json.dumps(report))
def remote(root,project,out,source,parent):
    from huggingface_hub import snapshot_download
    out.mkdir(parents=True,exist_ok=False)
    # Explicitly fetch the existing I140 base revision, no new family or model selection.
    base=Path(snapshot_download('Qwen/Qwen2.5-1.5B-Instruct',revision='989aa7980e4cf806f80c7fef2b1adb7bc71aa306',allow_patterns=['config.json','generation_config.json','tokenizer*','vocab.json','merges.txt','special_tokens_map.json','model.safetensors'],max_workers=2))
    expected={'model.safetensors':'dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee'}
    assert base.name=='989aa7980e4cf806f80c7fef2b1adb7bc71aa306' and sha_file(base/'model.safetensors')==expected['model.safetensors']
    base_lock={p.name:sha_file(p) for p in base.iterdir() if p.is_file()}
    parent_lock=json.loads(Path(parent).read_text())
    router_dir=Path(source)/'continued/continued';assert all(sha_file(router_dir/k)==v for k,v in parent_lock.items())
    install(root,project);lab=ExperimentLab(root,project,{'language-adapter':language_adapter(base,router_dir,base_lock,parent_lock)})
    p=out/'lifecycle-data.json';p.write_bytes(canonical({'train':[{'q':'What is the next integer after 41? Give one number.','a':'42'},{'q':'What is the sum of 2 and 5? Give one number.','a':'7'}],'holdout':[{'q':'Give the integer immediately after 11.','a':'12'}]}))
    s=spec('I145-native-language','language-adapter',p,parents=['e1544db4dca030e326049986e480ad12ea1d7031e191de87485f194e857bb5ea'],ram=9*1024**3,disk=2*1024**3,domain='software')
    assert lab.submit(s);rec=lab.run(s['id'],p);assert rec['result']['updates']==2;assert lab.verify_job(s['id'])==rec
    snap=snapshot(root,project,out/'snapshots')
    restored=restore(snap['path'],snap['anchor'],out/'restore')
    copy=ExperimentLab(out/'restore',project,{})
    shutil.copytree(lab.store/rec['anchor'],copy.store/rec['anchor'])
    assert copy.verify_job(s['id'])==rec
    # Archive one artifact copy + one native snapshot. No base-model redistribution.
    shutil.copytree(lab.store/rec['anchor'],out/'trained-artifact');shutil.rmtree(out/'restore')
    report={'native_receipt':rec,'snapshot':snap,'base_revision':base.name,'base_lock':base_lock,'parent_lock':parent_lock,'restored_exact':True,'scope':'two optimizer updates for native execution qualification only; no model quality claim','promoted':False}
    (out/'report.json').write_bytes(canonical(report));print('NEXUS_I145_NATIVE',json.dumps(report),flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['local','remote']);a.add_argument('--root',required=True);a.add_argument('--project',required=True);a.add_argument('--out',required=True);a.add_argument('--source');a.add_argument('--parent-lock');q=a.parse_args()
    (local if q.mode=='local' else remote)(Path(q.root),q.project,Path(q.out),*([q.source,q.parent_lock] if q.mode=='remote' else []))
