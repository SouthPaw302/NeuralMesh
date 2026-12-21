"""Operator-bounded sequential experiments on existing neural router weights."""
import argparse, json, os, re, shutil, sys, tempfile, time
from pathlib import Path
from contextlib import contextmanager
import fcntl
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'n36_n45'))
from lab import Ledger,consolidate
from lab_runtime import NeuralRouter,Brain,make_rows,TRAIN,TEST,canonical,fingerprint,sha_file,row_validate
from engine import route_score,LABELS
from corpus import EXPERIENCE,DEVELOPMENT,AUDIT
ARMS=('replay-control','balanced','targeted')
def read(p):return json.loads(Path(p).read_bytes())
def write(p,v):
    p=Path(p)
    with p.open('xb') as f:f.write(canonical(v));f.flush();os.fsync(f.fileno())
def norm(s):return ' '.join(re.findall('[a-z0-9]+',s.lower()))
def metrics(model,rows):
    pred=[model.predict(r['description']) for r in rows]
    return {'correct':sum(p==r['kind'] for p,r in zip(pred,rows)),'total':len(rows),'abstained':pred.count(None),'by_kind':{k:sum(p==r['kind'] for p,r in zip(pred,rows) if r['kind']==k) for k in LABELS},'predictions':pred}
def setup(brain,out,train_ids,dev,audit):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    if brain.router is None:raise ValueError('baseline router required')
    owned={p['data']['row']['id']:p for p in brain.rows() if p['data']['source']==brain.project}
    if not 6<=len(train_ids)<=48 or len(set(train_ids))!=len(train_ids):raise ValueError('experience limit')
    if not 6<=len(dev)<=48 or not 6<=len(audit)<=48:raise ValueError('evaluation limits')
    packets=[owned[i] for i in train_ids];fresh=[p['data']['row'] for p in packets]
    replay=make_rows(TRAIN,'i40-replay',1);retention=make_rows(TEST,'i40-retention',200)
    for r in dev+audit:row_validate(r)
    excluded=set(brain.router.trained)|set(owned)|{r['id'] for r in replay+retention}
    ids=[r['id'] for r in dev+audit]
    phrases=[norm(r['description']) for r in dev+audit]
    trainphrases={norm(r['description']) for r in replay+retention+[p['data']['row'] for p in owned.values()]}
    if len(set(ids))!=len(ids) or set(ids)&excluded or len(set(phrases))!=len(phrases) or set(phrases)&trainphrases:raise ValueError('evaluation leakage')
    if set(r['kind'] for r in fresh)!=set(LABELS):raise ValueError('experience must cover all kinds')
    brain.router.save(out/'baseline.npz')
    data={'fresh':fresh,'replay':replay,'development':dev,'audit':audit,'retention':retention}
    write(out/'corpus.json',data)
    # Targeted arm uses development metrics only, never audit.
    base_dev=metrics(brain.router,dev)
    errors={k:sum(r['kind']==k for r in dev)-base_dev['by_kind'][k] for k in LABELS}
    order=sorted(LABELS,key=lambda k:(-errors[k],k))
    priority=[r for k in order for r in fresh if r['kind']==k]
    # Weight worst two classes using only eligible verified samples; maintain equal row count.
    targeted=[r for r in priority if r['kind'] in order[:2]]
    pool=(targeted+priority)
    selected=(pool*((len(fresh)+len(pool)-1)//len(pool)))[:len(fresh)]
    control=(replay*((len(fresh)+len(replay)-1)//len(replay)))[:len(fresh)]
    rows={'replay-control':replay+control,'balanced':replay+fresh,'targeted':replay+selected}
    plan={'schema':1,'project':brain.project,'source_anchor':consolidate(brain)['anchor'],'packet_hashes':[p['sha256'] for p in packets],'baseline_sha256':sha_file(out/'baseline.npz'),'corpus_sha256':sha_file(out/'corpus.json'),'epochs':80,'max_trials':3,'arms':{k:[r['id'] for r in v] for k,v in rows.items()},'hypotheses':{'balanced':'verified balanced experiences improve routing over equal-budget replay','targeted':'extra weight on development-error classes improves routing'},'selection':'highest development correct, then fewest abstentions, then lexical arm; final audit only chosen candidate and control','retention_note':'legacy TEST phrases; retention, not independent audit'}
    write(out/'plan.json',plan);write(out/'anchor.json',{'plan_sha256':sha_file(out/'plan.json')})
    return plan
@contextmanager
def lock(out):
    with (out/'.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX);yield
def validate(out,anchor):
    if sha_file(out/'plan.json')!=anchor:raise ValueError('plan anchor mismatch')
    p=read(out/'plan.json');d=read(out/'corpus.json')
    if sha_file(out/'corpus.json')!=p['corpus_sha256'] or sha_file(out/'baseline.npz')!=p['baseline_sha256']:raise ValueError('immutable input mismatch')
    if p['max_trials']!=3 or p['epochs']!=80 or set(p['arms'])!=set(ARMS):raise ValueError('budget contract')
    return p,d
def verify_trial(out,arm,anchor,data):
    d=out/arm
    if not (d/'receipt.json').is_file():raise ValueError('trial incomplete')
    r=read(d/'receipt.json')
    if r['plan_sha256']!=anchor or r['arm']!=arm or sha_file(d/'model.npz')!=r['model_sha256']:raise ValueError('trial mismatch')
    if metrics(NeuralRouter.load(d/'model.npz'),data['development'])!=r['development']:raise ValueError('trial metric mismatch')
    return r
def advance(out,anchor):
    out=Path(out)
    with lock(out):
        p,d=validate(out,anchor)
        for arm in ARMS:
            if (out/arm).exists():verify_trial(out,arm,anchor,d);continue
            # Persist attempt reservation before training. Interrupted trials block until operator review.
            reservation=out/(arm+'.reserved')
            write(reservation,{'plan_sha256':anchor,'arm':arm})
            t=time.perf_counter();m=NeuralRouter.load(out/'baseline.npz');byid={r['id']:r for r in d['replay']+d['fresh']}
            ids=p['arms'][arm];m.fit([byid[i] for i in ids],epochs=p['epochs'])
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                folder=Path(tmp)/arm;folder.mkdir();m.save(folder/'model.npz')
                r={'arm':arm,'plan_sha256':anchor,'model_sha256':sha_file(folder/'model.npz'),'development':metrics(m,d['development']),'epochs':p['epochs'],'training_rows':len(ids),'seconds':time.perf_counter()-t}
                write(folder/'receipt.json',r);folder.rename(out/arm)
            return r
        return None
def finalize(out,anchor):
    out=Path(out)
    with lock(out):
        p,d=validate(out,anchor);reports={arm:verify_trial(out,arm,anchor,d) for arm in ARMS}
        winner=min(ARMS[1:],key=lambda a:(-reports[a]['development']['correct'],reports[a]['development']['abstained'],a))
        models={'baseline':NeuralRouter.load(out/'baseline.npz'),'replay-control':NeuralRouter.load(out/'replay-control/model.npz'),'selected':NeuralRouter.load(out/winner/'model.npz')}
        scores={k:{'development':metrics(m,d['development']),'audit':metrics(m,d['audit']),'retention':metrics(m,d['retention'])} for k,m in models.items()}
        a=scores['selected'];b=scores['baseline'];c=scores['replay-control']
        eligible=a['audit']['correct']>max(b['audit']['correct'],c['audit']['correct']) and a['retention']['correct']>=b['retention']['correct'] and a['audit']['abstained']<=b['audit']['abstained']
        report={'plan_sha256':anchor,'winner':winner,'selected_sha256':reports[winner]['model_sha256'],'scores':scores,'trials':reports,'eligible_for_review':eligible,'promoted':False,'scope':'synthetic six-class routing; not language-model improvement'}
        path=out/'final.json'
        if path.exists():
            if read(path)!=report:raise ValueError('final receipt altered')
        else:write(path,report)
        return report
def review(out,anchor,decision,reviewer):
    if decision not in ('retain','approve-research-candidate') or not isinstance(reviewer,str) or not 1<=len(reviewer)<=80:raise ValueError('review fields')
    out=Path(out);r=finalize(out,anchor)
    if decision!='retain' and not r['eligible_for_review']:raise PermissionError('candidate gate failed')
    with lock(out):
        result={'decision':decision,'reviewer':reviewer,'plan_sha256':anchor,'candidate_sha256':r['selected_sha256'],'final_sha256':sha_file(out/'final.json'),'active_model_changed':False}
        write(out/'review.json',result);return result
def main():
    from lab_runtime import open_project
    a=argparse.ArgumentParser();a.add_argument('op',choices=['setup','advance','finalize','review']);a.add_argument('--out',required=True);a.add_argument('--anchor');a.add_argument('--root');a.add_argument('--project');a.add_argument('--inputs');a.add_argument('--decision');a.add_argument('--reviewer');q=a.parse_args()
    if q.op=='setup':
        x=read(q.inputs);b=open_project(q.root,q.project);r=setup(b,q.out,x['train_ids'],x['development'],x['audit'])
        r={'plan':r,'anchor':sha_file(Path(q.out)/'plan.json')}
    else:
        if not q.anchor:raise ValueError('operator-pinned plan anchor required')
        if q.op=='advance':r=advance(q.out,q.anchor)
        elif q.op=='finalize':r=finalize(q.out,q.anchor)
        else:r=review(q.out,q.anchor,q.decision,q.reviewer)
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()
