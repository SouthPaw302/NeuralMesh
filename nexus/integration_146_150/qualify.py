"""Native model catalog exchange qualification, using already-trained artifact.
No new training or external project execution."""
import json,sys,shutil,argparse
from pathlib import Path
from catalog import Catalog,sha_file
from lab_runtime import install,snapshot,restore
from experiments import canonical
def run(root,source,out):
    out.mkdir(exist_ok=False,parents=True)
    a=Catalog(root,source)
    own=a.register('I141-calibration');anchor=own['anchor'];assert a.register('I141-calibration')==own
    # Fixture project brains: no claim of credentialed live project access.
    dest='media-lab-fixture';third='science-lab-fixture'
    install(root,dest,scopes=[source]);install(root,third,scopes=[])
    b=Catalog(root,dest);c=Catalog(root,third)
    try:a.export(anchor,dest,out/'denied.zip');raise AssertionError('outbound denied')
    except PermissionError:pass
    a.allow_export(dest)
    handoff=a.export(anchor,dest,out/'handoff.zip')
    assert b.receive(handoff['path'],expected_sha=handoff['sha256'],authenticated_source=source)['inserted']
    assert not b.receive(handoff['path'],expected_sha=handoff['sha256'],authenticated_source=source)['inserted']
    assert b.verify_model(anchor)==own
    try:c.receive(handoff['path'],expected_sha=handoff['sha256'],authenticated_source=source);raise AssertionError('source permission')
    except PermissionError:pass
    try:b.receive(handoff['path'],expected_sha='0'*64,authenticated_source=source);raise AssertionError('digest')
    except ValueError:pass
    b.allow_export(third)
    try:b.export(anchor,third,out/'transitive.zip');raise AssertionError('transitive export')
    except PermissionError:pass
    a.revoke_export(dest)
    try:a.export(anchor,dest,out/'revoked.zip');raise AssertionError('revocation')
    except PermissionError:pass
    fb=b.add_feedback(anchor,'proof-check','Calibration artifact restored; independent proof status is not asserted.',handoff['sha256'])
    assert fb['data']['verified'] is False
    try:b.add_feedback(anchor,'human-preference','not appropriate',handoff['sha256']);raise AssertionError('criterion')
    except ValueError:pass
    s=snapshot(root,dest,out/'snapshots');restore(s['path'],s['anchor'],out/'restored')
    restored=Catalog(out/'restored',dest)
    shutil.copytree(b.store/anchor,restored.store/anchor)
    assert restored.verify_model(anchor)==own and len(restored.list())==1
    report={'source':source,'fixture_destination':dest,'anchor':anchor,'handoff':handoff,'native_snapshot':s,'model_restored_exact':True,'checks':['register only verified experiment','idempotent registration','deny ungranted outbound','explicit grant','authorized import','deduplicate import','exact weight manifest','deny unauthorized incoming','reject bad archive SHA','deny transitive re-export','revoke outbound grant','Pulse feedback retained as unverified','reject wrong domain criterion','snapshot and artifact restoration'],'feedback':fb,'scope':'local native model catalog, fixture exchange, no live credentialed project action or model promotion'}
    (out/'report.json').write_bytes(canonical(report));print(json.dumps(report))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--source',required=True);p.add_argument('--out',required=True);a=p.parse_args();run(Path(a.root),a.source,Path(a.out))
