"""Local continuation of previously archived project state; no private state in Git."""
import argparse
from lab import *
from lab_runtime import restore,snapshot,load
def main():
    a=argparse.ArgumentParser();a.add_argument('--archive',required=True);a.add_argument('--handoff',required=True);a.add_argument('--out',required=True);q=a.parse_args()
    out=Path(q.out).resolve();out.mkdir(parents=True,exist_ok=False)
    m=load(q.handoff)
    if sha_file(q.archive)!=m['sha256']:raise ValueError('prior archive digest')
    b=restore(q.archive,m['anchor'],out/'state')
    assert b.export()['sha256']==m['export_sha']
    before=consolidate(b);l=Ledger(b)
    phrases={
      'arithmetic':['aggregate all signed amounts','accumulate every integer'],
      'descriptive':['measure distribution center and variation','calculate average and sample median'],
      'digest':['generate message fingerprint','compute cryptographic checksum of text'],
      'temperature':['transform Celsius degrees to thermal scales','convert centigrade to kelvin'],
      'dot_product':['sum vector pairwise multiplications','evaluate inner product of components'],
      'threshold':['check if quantity clears target level','compare number to required floor']}
    rows=make_rows(phrases,'nexus45-experience',900)
    for r in rows:assert l.submit(r)
    assert l.work()==12
    holdout=make_rows({'arithmetic':['add all amounts','sum every number'], 'descriptive':['calculate population spread and mean','find median and variance'], 'digest':['hash input text','compute message sha256'], 'temperature':['fahrenheit from centigrade','Celsius conversion to Kelvin'], 'dot_product':['multiply paired vector entries','calculate vector scalar product'], 'threshold':['is quantity above cutoff','check target acceptance limit']},'nexus45-independent',1000)
    report=experiment(b,[r['id'] for r in rows],holdout,out/'model')
    after=consolidate(b);assert after['owned']==before['owned']+12
    snap=snapshot(out/'state','neuralmesh',out/'snapshots')
    result={'source_archive_sha256':m['sha256'],'source_anchor':m['anchor'],'before':before['owned'],'after':after['owned'],'jobs':l.counts(),'model':report,'snapshot':snap}
    (out/'evidence.json').write_bytes(canonical(result));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
