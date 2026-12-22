"""Restore a verified I145 runner artifact and register it into a local Nexus vault.
Operator supplies the archive provenance/digest from the authorized runner.
"""
import argparse,json,zipfile,stat,shutil
from pathlib import Path,PurePosixPath
from catalog import Catalog,sha_file
from lab_runtime import restore,install,snapshot
from experiments import verify,canonical
def run(archive,expected_sha,root,out,target):
    if sha_file(archive)!=expected_sha:raise ValueError('runner artifact digest')
    out.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        names=set()
        for i in z.infolist():
            n=PurePosixPath(i.filename)
            if n.is_absolute() or '..' in n.parts or '\\' in i.filename or i.filename in names or stat.S_ISLNK(i.external_attr>>16):raise ValueError('archive member')
            names.add(i.filename)
        if len(names)>64 or sum(i.file_size for i in z.infolist())>16*1024**3:raise ValueError('archive bounds')
        z.extractall(out)
    r=json.loads((out/'report.json').read_text());s=r['snapshot'];snap=out/'snapshots'/(s['anchor']+'.zip')
    if sha_file(snap)!=s['sha256']:raise ValueError('snapshot digest')
    b=restore(snap,s['anchor'],root)
    c=Catalog(root,b.project);a=r['native_receipt']['anchor'];verify(out/'trained-artifact',a)
    shutil.copytree(out/'trained-artifact',c.lab.store/a)
    if c.lab.verify_job(r['native_receipt']['id'])!=r['native_receipt']:raise ValueError('runner receipt mismatch')
    record=c.register(r['native_receipt']['id'])
    if not (root/target).exists():install(root,target,scopes=[b.project])
    vault=Catalog(root,target);c.allow_export(target)
    transfer=c.export(a,target,out/'vault-transfer.zip')
    vault.receive(transfer['path'],expected_sha=transfer['sha256'],authenticated_source=b.project)
    assert vault.verify_model(a)==record and record['activation']=='review-only'
    v=snapshot(root,target,out/'vault-snapshots')
    report={'runner_archive_sha256':expected_sha,'native_receipt':r['native_receipt'],'runner_snapshot_verified':True,'local_runner_brain_restored':True,'vault':target,'transfer':transfer,'vault_snapshot':v,'catalog_record':record,'scope':'adapter and ledger integrity restored in local Nexus; executable inference restore qualified on runner only'}
    (out/'vault-proof.json').write_bytes(canonical(report));return report
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--archive',required=True);a.add_argument('--sha256',required=True);a.add_argument('--root',required=True);a.add_argument('--out',required=True);a.add_argument('--target',required=True);q=a.parse_args()
    print(json.dumps(run(Path(q.archive),q.sha256,Path(q.root),Path(q.out),q.target)))
