import argparse, json, tempfile, subprocess, sys
from pathlib import Path
from nexus import *
from lab_runtime import make_rows, TEST
def qualify(out):
    base=json.loads((ROOT/'baseline.json').read_text());checks=[]
    def ck(n,v):
        assert v,n;checks.append(n)
    def reject(n,f):
        try:f()
        except (ValueError,FileExistsError,PermissionError):checks.append(n);return
        raise AssertionError(n)
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)/'state';a='fixture/godrender';b='fixture/libertydj'
        x=onboard(root,a,commit='a'*40);y=onboard(root,b,commit='b'*40)
        ck('separate project identities',x['project']!=y['project'])
        ck('canonical repository case',project_id(a.upper())==x['project'])
        ck('owner namespace',project_id('another/godrender')!=x['project'])
        ck('no implicit federation',x['allowed_sources']==[] and y['allowed_sources']==[])
        ck('no remote dispatch',not x['external_dispatch'])
        reject('duplicate onboarding',lambda:onboard(root,a))
        reject('path traversal',lambda:onboard(root,'../foo'))
        reject('unvalidated commit',lambda:onboard(root,'fixture/test',commit='bogus'))
        ba=open_project(root,x['project']);bb=open_project(root,y['project'])
        row=make_rows(TEST,'onboard',20)[0];ba.execute(row)
        ck('own experience visible',inspect(root,a)['experiences']==1)
        ck('other brain isolated',inspect(root,b)['experiences']==0)
        bundle=ba.export()
        reject('ungranted federation rejected',lambda:bb.ingest(bundle,expected_sha=bundle['sha256']))
        snap=snapshot(root,x['project'],Path(td)/'snapshots')
        restored=restore(snap['path'],snap['anchor'],Path(td)/'restored')
        ck('repo identity and experience restored',inspect(Path(td)/'restored',a)==inspect(root,a))
        ck('snapshot digest',sha_file(snap['path'])==snap['sha256'])
        entries=base['entries']
        ck('baseline clean',check_tree(base,entries)['pass'])
        changed=[list(e) for e in entries];i=next(i for i,e in enumerate(changed) if e[3]=='blob');changed[i][1]='0'*40
        ck('existing modification detected',not check_tree(base,changed)['pass'])
        ck('existing removal detected',not check_tree(base,entries[:i]+entries[i+1:])['pass'])
        ck('unexpected addition detected',not check_tree(base,entries+[['cloud/unexpected.js','0'*40,'100644','blob']])['pass'])
        ck('approved additive paths',check_tree(base,entries+[['nexus/integration_01_10/new.py','0'*40,'100644','blob']])['pass'])
        ck('ten pinned model roles',sum(len(v) for v in base['models'].values())==10)
        ck('strict model revisions',all(re.fullmatch('[0-9a-f]{40}',m['revision']) for v in base['models'].values() for m in v.values()))
        cli=json.loads(subprocess.check_output([sys.executable,str(ROOT/'nexus.py'),'status','--root',str(root),'--repo',a],timeout=15))
        ck('CLI status',cli==inspect(root,a))
    report={'checks':checks,'passed':len(checks),'baseline_commit':base['head'],'protected_files':sum(e[3]!='tree' for e in base['entries']),'model_roles':sum(len(v) for v in base['models'].values()),'workflow_count':sum(e[0].startswith('.github/workflows/') and e[3]=='blob' for e in base['entries']),'qualification':'fixture project brains; no real project remote auth or production deployment'}
    Path(out).write_bytes(canonical(report));print(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);qualify(p.parse_args().out)
