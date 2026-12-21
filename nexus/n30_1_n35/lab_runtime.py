"""Nexus lab: portable, explicitly scoped resource and project runtime."""
import argparse, hashlib, json, os, re, shutil, sqlite3, sys, tempfile, time, uuid, zipfile
from pathlib import Path
from contextlib import closing
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'n21_n30'))
from federation import Brain, name, check_packet, fingerprint, row_validate, canonical, packet
from engine import NeuralRouter, LABELS, TRAIN, TEST, make_rows, receipt_for, checked
SCHEMA='NEXUS/3'
MAX_PACKET=8_000_000
def sha_file(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write_new(path, data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(data)
def json_new(p,v):write_new(p,canonical(v))
def load(p):
    p=Path(p)
    if p.stat().st_size>MAX_PACKET:raise ValueError('oversized record')
    return json.loads(p.read_bytes())
def caps(root):
    ram=None
    try:
        ram=int(os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_AVPHYS_PAGES'))
    except (AttributeError,ValueError):pass
    for p in ('/sys/fs/cgroup/memory.max','/sys/fs/cgroup/memory/memory.limit_in_bytes'):
        try:
            v=int(Path(p).read_text().strip())
            if 0<v<2**60:ram=min(ram,v) if ram else v
        except (ValueError,OSError):pass
    return {'cpu':os.cpu_count() or 1,'ram_available':ram,'disk_available':shutil.disk_usage(root).free,'ffmpeg':bool(shutil.which('ffmpeg')),'codex_cli_present':bool(shutil.which('codex')),'openclaw_present':bool(shutil.which('openclaw')),'gpu_verified':False}
def schedule(rows, resources, *, max_workers=4, remote_budget=0):
    # Host-provided capabilities only. One bounded wave; no implicit remote dispatch.
    if not 1<=max_workers<=20 or not 0<=remote_budget<=20:raise ValueError('budget')
    for r in rows:
        if set(r)!= {'id','bytes','units','kind','model','priority'} or not isinstance(r['id'],str) or r['kind'] not in LABELS or type(r['bytes']) is not int or r['bytes']<0 or type(r['units']) is not int or not 1<=r['units']<=4096 or r['priority'] not in ('urgent','normal') or not isinstance(r['model'],str):raise ValueError('bad task')
    if len(rows)>64 or len({r['id'] for r in rows})!=len(rows):raise ValueError('duplicate or excessive tasks')
    free=resources.get('ram_available')
    local_limit=max(0,min((free or 0)-256*1024**2,resources['disk_available']//2))
    limit=min(max_workers,resources['cpu']);groups=[];deferred=[];allocated=0
    for r in sorted(rows,key=lambda x:(x['priority']!='urgent',x['id'])):
        grouped=next((g for g in groups if r['priority']=='normal' and g['model']==r['model'] and g['bytes']==r['bytes'] and g['units']+r['units']<=4096 and len(g['tasks'])<8),None)
        if grouped:
            grouped['tasks'].append(r['id']);grouped['units']+=r['units'];continue
        if len(groups)<limit and allocated+r['bytes']<=local_limit:
            groups.append(dict(backend='local',model=r['model'],bytes=r['bytes'],units=r['units'],tasks=[r['id']]));allocated+=r['bytes']
        elif remote_budget>0:
            deferred.append({'id':r['id'],'reason':'requires reviewed runner dispatch','remote_candidate':True});remote_budget-=1
        else:deferred.append({'id':r['id'],'reason':'budget or capacity','remote_candidate':False})
    return {'groups':groups,'deferred':deferred,'bytes_reserved':allocated,'limit_bytes':local_limit}
def install(root, project, *, scopes=(), router=None):
    name(project)
    # Trusted local host supplies root; project name is validated by N21.
    p=Path(root)/project
    if p.exists():raise FileExistsError(p)
    b=Brain(root,project,router,allowed_sources=scopes)
    json_new(p/'project.json',{'schema':SCHEMA,'project':project,'sources':sorted(set(name(s) for s in scopes)),'auto_train':False})
    if router:router.save(p/'router.npz')
    return b
def open_project(root,project):
    p=Path(root)/name(project);spec=load(p/'project.json')
    if spec.get('schema')!=SCHEMA or spec.get('project')!=project:raise ValueError('project binding')
    router=NeuralRouter.load(p/'router.npz') if (p/'router.npz').is_file() else None
    return Brain(root,project,router,allowed_sources=spec['sources'])
def snapshot(root,project,store):
    b=open_project(root,project);p=b.root;store=Path(store);store.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        t=Path(td)
        with closing(b.connect()) as src,closing(sqlite3.connect(t/'brain.sqlite')) as dst:
            src.backup(dst);assert dst.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        shutil.copyfile(p/'project.json',t/'project.json')
        if (p/'router.npz').exists():shutil.copyfile(p/'router.npz',t/'router.npz')
        files={f.name:sha_file(f) for f in sorted(t.iterdir())}
        manifest={'schema':SCHEMA,'project':project,'files':files};anchor=fingerprint(manifest)
        out=store/(anchor+'.zip')
        if not out.exists():
            temp=store/(uuid.uuid4().hex+'.tmp')
            try:
                with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as z:
                    for f in sorted(t.iterdir()):z.write(f,f.name)
                    z.writestr('manifest.json',canonical(manifest))
                try:os.link(temp,out)
                except FileExistsError:pass
            finally:temp.unlink(missing_ok=True)
        verify_archive(out,anchor)
        return {'anchor':anchor,'path':str(out),'sha256':sha_file(out)}
def verify_archive(archive,anchor):
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist()
        if len(entries)>4 or sum(x.file_size for x in entries)>MAX_PACKET or len({x.filename for x in entries})!=len(entries):raise ValueError('archive limit')
        m=json.loads(z.read('manifest.json'))
        if m.get('schema')!=SCHEMA or fingerprint(m)!=anchor:raise ValueError('bad manifest anchor')
        name(m['project'])
        if set(m['files']) not in ({'brain.sqlite','project.json'},{'brain.sqlite','project.json','router.npz'}) or set(z.namelist())!=set(m['files'])|{'manifest.json'}:raise ValueError('invalid archive paths')
        files={n:z.read(n) for n in m['files']}
        if any(hashlib.sha256(v).hexdigest()!=m['files'][n] for n,v in files.items()):raise ValueError('bad file hash')
        return m,files
def restore(archive,anchor,root):
    m,files=verify_archive(archive,anchor);root=Path(root);root.mkdir(parents=True,exist_ok=True);p=root/m['project']
    if p.exists():raise FileExistsError(p)
    with tempfile.TemporaryDirectory(dir=root) as td:
        parent=Path(td);candidate=parent/m['project'];candidate.mkdir()
        for n,v in files.items():write_new(candidate/n,v)
        b=open_project(parent,m['project'])
        with closing(b.connect()) as c:
            assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        b.rows()
        # Do not replace an existing nonempty project. Trusted single-writer install namespace.
        if p.exists():raise FileExistsError(p)
        candidate.rename(p)
    return open_project(root,m['project'])
def discover(b,kind,query):
    if kind not in LABELS or not isinstance(query,str) or len(query)>2000:raise ValueError('bad discovery')
    words=set(re.findall(r'[a-z0-9]+',query.lower()))
    result=[]
    for p in b.rows():
        d=p['data'];r=d['row']
        if d['source']!=b.project and d['source'] not in b.allowed:continue
        if r['kind']!=kind:continue
        score=len(words&set(re.findall(r'[a-z0-9]+',r['description'].lower())))
        if score:result.append({'source':d['source'],'id':r['id'],'score':score,'sha256':p['sha256']})
    return sorted(result,key=lambda x:(-x['score'],x['sha256']))[:20]
def specialist(root,project,kind,train,holdout):
    # Train project-local candidate; do not auto-promote. Only verified own examples.
    b=open_project(root,project)
    owned={p['data']['row']['id']:p['data']['row'] for p in b.rows() if p['data']['source']==project}
    if kind not in LABELS or not train or not holdout or len(train)>1000:raise ValueError('dataset')
    if not set(train)<=owned.keys() or len(set(train))!=len(train):raise ValueError('unknown or duplicate training experience')
    rows=[owned[i] for i in train]
    if any(r['kind']!=kind for r in rows):raise ValueError('wrong specialization')
    train_text={r['description'].strip().lower() for r in rows}
    for r in holdout:row_validate(r)
    if any(r['id'] in owned or r['description'].strip().lower() in train_text for r in holdout):raise ValueError('holdout leakage')
    # Preserve base weights and rehearse all categories, not a single-class collapse.
    base=b.router or NeuralRouter();candidate=NeuralRouter()
    for k in ('w','b','v','c'):setattr(candidate,k,getattr(base,k).copy())
    candidate.trained=set(base.trained)
    replay=make_rows(TRAIN,'n35-replay',1)
    augmented=replay+[dict(r,id=project+':'+r['id']) for r in rows]
    before=sum(base.predict(r['description'])==r['kind'] for r in holdout)
    candidate.fit(augmented,epochs=80)
    after=sum(candidate.predict(r['description'])==r['kind'] for r in holdout)
    candidate_dir=b.root/'candidates'/uuid.uuid4().hex;candidate_dir.mkdir(parents=True)
    candidate.save(candidate_dir/'router.npz')
    report={'kind':kind,'before':before,'after':after,'total':len(holdout),'training_verified':len(rows),'replay':len(replay),'weights_sha256':sha_file(candidate_dir/'router.npz'),'promoted':False}
    json_new(candidate_dir/'report.json',report);return report
def send(sender, recipient, bundle, message_id):
    # Transport envelope contains only explicitly exported verified experiences.
    name(recipient)
    if not re.fullmatch(r'[a-f0-9]{32}',message_id):raise ValueError('message id')
    if bundle!=sender.export():raise ValueError('only own verified export supported')
    data={'schema':SCHEMA,'from':sender.project,'to':recipient,'id':message_id,'bundle':bundle}
    return {'data':data,'sha256':fingerprint(data)}
def receive(recipient,message,expected_sha):
    if set(message)!= {'data','sha256'} or fingerprint(message['data'])!=expected_sha or message['sha256']!=expected_sha:raise ValueError('envelope integrity')
    d=message['data']
    if set(d)!= {'schema','from','to','id','bundle'} or d['schema']!=SCHEMA or d['to']!=recipient.project or d['from'] not in recipient.allowed or d['from']!=d['bundle']['data']['project'] or not re.fullmatch(r'[a-f0-9]{32}',d['id']):raise PermissionError('message scope')
    # N21 importer independently re-verifies receipts and transactionally deduplicates.
    # Persistent acknowledgement ledger written only after successful import; crash before ack is safely replayable.
    with closing(recipient.connect()) as c,c:
        c.execute('CREATE TABLE IF NOT EXISTS inbox (id TEXT PRIMARY KEY,sha TEXT NOT NULL,done INTEGER NOT NULL)')
        c.execute('BEGIN IMMEDIATE')
        previous=c.execute('SELECT sha,done FROM inbox WHERE id=?',(d['id'],)).fetchone()
        if previous:
            if previous[0]!=expected_sha:raise ValueError('message identity conflict')
            if previous[1]:return {'status':'duplicate','inserted':0,'sha256':expected_sha}
        else:c.execute('INSERT INTO inbox VALUES(?,?,0)',(d['id'],expected_sha))
    count=recipient.ingest(d['bundle'],expected_sha=d['bundle']['sha256'])
    with closing(recipient.connect()) as c,c:
        c.execute('UPDATE inbox SET done=1 WHERE id=? AND sha=?',(d['id'],expected_sha))
        if c.execute('SELECT sha FROM inbox WHERE id=?',(d['id'],)).fetchone()[0]!=expected_sha:raise ValueError('message identity conflict')
    return {'status':'accepted','inserted':count,'sha256':expected_sha}
def _run_group(rows):
    return os.getpid(),[(r,receipt_for(r)) for r in rows]
def execute_plan(brain,rows,plan):
    """Dispatch a host-created bounded local plan. Never use a remote candidate as a command."""
    byid={r['id']:r for r in rows}
    ids=[i for g in plan['groups'] for i in g['tasks']]
    deferred=[r['id'] for r in plan['deferred']]
    if len(ids)+len(deferred)!=len(rows) or set(ids+deferred)!=set(byid) or len(set(ids+deferred))!=len(rows):raise ValueError('plan/request mismatch')
    if len(plan['groups'])>20 or any(g['backend']!='local' or not 1<=len(g['tasks'])<=8 for g in plan['groups']):raise ValueError('invalid local groups')
    if not ids:return {'verified':0,'pids':[]}
    from multiprocessing import get_context
    with ProcessPoolExecutor(max_workers=len(plan['groups']),mp_context=get_context('spawn')) as pool:
        results=list(pool.map(_run_group,[[byid[i] for i in g['tasks']] for g in plan['groups']]))
    packets=[packet(brain.project,row,r) for _,values in results for row,r in values]
    brain._insert(packets)
    return {'verified':len(packets),'pids':sorted({pid for pid,_ in results})}
