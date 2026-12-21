"""Public synthetic proof; optional local continuation of prior private checkpoint."""
import argparse, json, shutil, sys, os
from pathlib import Path
from research import *
from lab_runtime import install,restore,snapshot
def run(out,archive=None,anchor=None):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False);root=out/'state'
    if archive:
        b=restore(archive,anchor,root)
        assert b.router is not None
    else:
        model=NeuralRouter();model.fit(make_rows(TRAIN,'base',1))
        b=install(root,'neuralmesh',router=model)
    before=consolidate(b);l=Ledger(b)
    rows=make_rows(EXPERIENCE,'i40-experience',1200)
    dev=make_rows(DEVELOPMENT,'i40-dev',1400);audit=make_rows(AUDIT,'i40-audit',1600)
    checks=[]
    def ck(n,v):
        assert v,n;checks.append(n)
    def reject(n,f):
        try:f()
        except (ValueError,PermissionError,FileExistsError,KeyError):checks.append(n);return
        raise AssertionError(n)
    for r in rows:ck('verified submitted '+r['id'],l.submit(r))
    ck('actual verified experiences',l.work()==24 and consolidate(b)['owned']==before['owned']+24)
    ids=[r['id'] for r in rows]
    bad=out/'leak';reject('exact train/eval leakage',lambda:setup(b,bad,ids,[rows[0]]+dev[1:],audit))
    exp=out/'experiment';plan=setup(b,exp,ids,dev,audit);a=sha_file(exp/'plan.json')
    ck('equal training row budgets',len(set(map(len,plan['arms'].values())))==1)
    ck('plan binds verified source',plan['source_anchor']==consolidate(b)['anchor'] and len(plan['packet_hashes'])==24)
    reject('wrong plan anchor',lambda:advance(exp,'0'*64))
    # A simulated interrupted reservation must not be silently retried.
    reservation=exp/'replay-control.reserved';write(reservation,{'arm':'replay-control'})
    reject('interrupted trial fenced',lambda:advance(exp,a));reservation.unlink() # explicit fixture operator reconciliation
    r=advance(exp,a);ck('control actually trained',r['arm']=='replay-control' and r['model_sha256']!=plan['baseline_sha256'])
    reject('premature final audit',lambda:finalize(exp,a))
    # Separate CLI process resumes the next trial from durable files.
    import subprocess
    r=json.loads(subprocess.check_output([sys.executable,str(HERE/'research.py'),'advance','--out',str(exp),'--anchor',a],timeout=30))
    ck('process restart resumes next arm',r['arm']=='balanced')
    ck('third candidate completed',advance(exp,a)['arm']=='targeted')
    ck('budget exhausted',advance(exp,a) is None)
    final=finalize(exp,a)
    ck('final selection only two candidates',final['winner'] in ('balanced','targeted') and len(final['trials'])==3)
    ck('deterministic final verification',finalize(exp,a)==final)
    model=exp/final['winner']/'model.npz';orig=model.read_bytes();model.write_bytes(orig+b'x')
    reject('candidate tampering rejected',lambda:finalize(exp,a));model.write_bytes(orig)
    ck('active router unchanged',sha_file(b.root/'router.npz')==plan['baseline_sha256'])
    if not final['eligible_for_review']:reject('failed gate blocks approval',lambda:review(exp,a,'approve-research-candidate','fixture-reviewer'))
    rv=review(exp,a,'retain','fixture-reviewer');ck('review record, no activation',not rv['active_model_changed'])
    reject('duplicate review rejected',lambda:review(exp,a,'retain','fixture-reviewer'))
    ss=snapshot(root,b.project,out/'snapshots');shutil.copyfile(ss['path'],out/'brain.zip')
    # Bundle immutable experiment files (no temporary reservation secrets).
    import zipfile
    bundle=out/'research.zip'
    files={str(p.relative_to(exp)):sha_file(p) for p in exp.rglob('*') if p.is_file() and p.name!='.lock'}
    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
        for name in files:z.write(exp/name,name)
        z.writestr('manifest.json',canonical(files))
    handoff={'plan_sha256':a,'research_sha256':sha_file(bundle),'brain_sha256':sha_file(out/'brain.zip'),'brain_anchor':ss['anchor'],'export_sha':b.export()['sha256'],'owned':consolidate(b)['owned'],'final_sha256':sha_file(exp/'final.json')}
    write(out/'handoff.json',handoff)
    result={'checks':checks,'passed':len(checks),'before':before['owned'],'after':consolidate(b)['owned'],'final':final,'review':rv,'handoff':handoff,'source_restored':bool(archive),'github_run':os.getenv('GITHUB_RUN_ID')}
    write(out/'evidence.json',result);print(json.dumps(result,indent=2))
def consume(folder,out):
    import zipfile
    folder=Path(folder);out=Path(out);out.mkdir(parents=True,exist_ok=False);h=read(folder/'handoff.json')
    assert sha_file(folder/'brain.zip')==h['brain_sha256'] and sha_file(folder/'research.zip')==h['research_sha256']
    b=restore(folder/'brain.zip',h['brain_anchor'],out/'state');assert b.export()['sha256']==h['export_sha'] and consolidate(b)['owned']==h['owned']
    exp=out/'experiment';exp.mkdir()
    with zipfile.ZipFile(folder/'research.zip') as z:
        manifest=json.loads(z.read('manifest.json'))
        allowed={'baseline.npz','corpus.json','plan.json','anchor.json','final.json','review.json'}|{a+s for a in ARMS for s in ('.reserved','/receipt.json','/model.npz')}
        assert set(manifest)==allowed and set(z.namelist())==allowed|{'manifest.json'} and len(z.infolist())==len(allowed)+1
        assert sum(x.file_size for x in z.infolist())<2_000_000
        for n,sha in manifest.items():
            p=exp/n;p.parent.mkdir(exist_ok=True);p.write_bytes(z.read(n));assert sha_file(p)==sha
    final=finalize(exp,h['plan_sha256']);assert sha_file(exp/'final.json')==h['final_sha256']
    assert sha_file(b.root/'router.npz')==read(exp/'plan.json')['baseline_sha256']
    result={'restored_experience':h['owned'],'export_sha':h['export_sha'],'selected':final['winner'],'selected_sha256':final['selected_sha256'],'audit':final['scores']['selected']['audit'],'final_sha256':h['final_sha256'],'github_run':os.getenv('GITHUB_RUN_ID')}
    write(out/'evidence.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','consume']);p.add_argument('--out',required=True);p.add_argument('--archive');p.add_argument('--anchor');p.add_argument('--folder');q=p.parse_args()
    if q.action=='prepare':run(q.out,q.archive,q.anchor)
    else:consume(q.folder,q.out)
