"""Host-owned, offline-first onboarding. Never clones or modifies a target repo."""
import argparse, json, re, sys, subprocess
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'n30_1_n35'))
from lab_runtime import install, open_project, snapshot, restore, caps, canonical, fingerprint, sha_file
from federation import name
from engine import NeuralRouter
REPO=re.compile(r'[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}')
def repo_id(repo):
    if not REPO.fullmatch(repo) or any(x in ('.','..') for x in repo.split('/')):raise ValueError('invalid repository')
    return repo.lower()
def project_id(repo):
    # Owner included to avoid accidental same-name repo collisions.
    return name('repo-'+fingerprint(repo_id(repo))[:20])
def onboard(root,repo,*,commit=None):
    repo=repo_id(repo);project=project_id(repo)
    if commit is not None and not re.fullmatch(r'[0-9a-f]{40}',commit):raise ValueError('invalid baseline commit')
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    target=root/project
    if target.exists():raise FileExistsError('project already exists; inspect before migration')
    brain=install(root,project)
    # The repository binding travels within the existing snapshot's SQLite database.
    with closing(brain.connect()) as c,c:
        c.execute('CREATE TABLE nexus_project_binding (id INTEGER PRIMARY KEY CHECK(id=1), repo TEXT NOT NULL, baseline TEXT)')
        c.execute('INSERT INTO nexus_project_binding VALUES(1,?,?)',(repo,commit))
    return inspect(root,repo)
def inspect(root,repo):
    repo=repo_id(repo);project=project_id(repo)
    b=open_project(root,project)
    with closing(b.connect()) as c:
        row=c.execute('SELECT repo,baseline FROM nexus_project_binding WHERE id=1').fetchone()
    if not row or row[0]!=repo:raise ValueError('repo binding mismatch')
    return {'repo':repo,'project':project,'baseline':row[1],'allowed_sources':sorted(b.allowed),'experiences':len(b.rows()),'router_installed':b.router is not None,'external_dispatch':False}
def check_tree(baseline,current):
    old={p:(s,m,t) for p,s,m,t in baseline['entries'] if t!='tree'}
    now={p:(s,m,t) for p,s,m,t in current if t!='tree'}
    changed=sorted(p for p,v in old.items() if now.get(p)!=v)
    added=sorted(set(now)-set(old))
    unexpected=[p for p in added if not(p.startswith('nexus/integration_01_10/') or p=='.github/workflows/nexus-integration-01-10.yml')]
    return {'protected':len(old),'changed_or_removed':changed,'unexpected_additions':unexpected,'added':added,'pass':not changed and not unexpected}
def git_tree(repo):
    raw=subprocess.check_output(['git','-C',str(repo),'ls-tree','-rz','HEAD'],timeout=15)
    rows=[]
    for line in raw.split(b'\0'):
        if line:
            meta,p=line.split(b'\t',1);mode,t,sha=meta.decode().split();rows.append([p.decode(),sha,mode,t])
    return rows
def main():
    p=argparse.ArgumentParser(prog='nexus');s=p.add_subparsers(dest='op',required=True)
    for op in ('init','status','snapshot'):
        a=s.add_parser(op);a.add_argument('--root',required=True);a.add_argument('--repo',required=True)
        if op=='init':a.add_argument('--commit')
        if op=='snapshot':a.add_argument('--store',required=True)
    a=s.add_parser('verify-tree');a.add_argument('--checkout',required=True);a.add_argument('--baseline',default=str(ROOT/'baseline.json'))
    q=p.parse_args()
    if q.op=='init':result=onboard(q.root,q.repo,commit=q.commit)
    elif q.op=='status':result=inspect(q.root,q.repo)
    elif q.op=='snapshot':
        inspect(q.root,q.repo);result=snapshot(q.root,project_id(q.repo),q.store)
    else:
        result=check_tree(json.loads(Path(q.baseline).read_text()),git_tree(q.checkout))
    print(json.dumps(result,indent=2))
    if q.op=='verify-tree' and not result['pass']:sys.exit(1)
if __name__=='__main__':main()
