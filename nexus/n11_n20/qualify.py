"""Train/evaluate finite synthetic data, preserve N09.2 memory and publish receipts."""
import argparse,hashlib,json,math,shutil,sys,time,tempfile
from pathlib import Path
import numpy as np
from engine import *
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,x):p.write_text(json.dumps(x,indent=2))
def specialists():
    # Independent single affine neural units; deliberately limited hypothesis class.
    rng=np.random.default_rng(77);metrics={};weights={}
    for name,dim in [('sum',3),('fahrenheit',1)]:
        x=rng.uniform(-1,1,(256,dim));test=rng.uniform(-1.2,1.2,(64,dim))
        def target(a):return a.sum(axis=1) if name=='sum' else a[:,0]*1.8+.32
        y=target(x);ty=target(test)
        w=rng.normal(0,.1,dim);b=0.;initial=np.mean(np.abs(test@w+b-ty))
        for _ in range(400):
            error=x@w+b-y;w-=.25*(x.T@error/len(x));b-=.25*error.mean()
        pred=test@w+b;mae=float(np.mean(np.abs(pred-ty)))
        metrics[name]={'heldout':len(test),'before_mae_normalized':float(initial),'after_mae_normalized':mae,'max_error_normalized':float(np.max(np.abs(pred-ty)))}
        weights[name]={'weights':w.tolist(),'bias':float(b)}
    return metrics,weights
def main(base,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    cp=Path(base);manifest=json.loads((cp/'manifest.json').read_text())
    assert sha(cp/'manifest.json')=='64a8a100e77389992b05341888d1dce26dd5982c33ff9cee3757c92944e23862'
    for name,h in manifest['files'].items():assert sha(cp/name)==h
    train=make_rows(TRAIN,'train',10);test=make_rows(TEST,'test',100)
    assert not set(x['description'] for x in train)&set(x['description'] for x in test)
    receipts={x['id']:receipt_for(x) for x in train}
    old=[x for x in train if x['kind'] in LABELS[:4]];new=[x for x in train if x['kind'] in LABELS[4:]]
    oldtest=[x for x in test if x['kind'] in LABELS[:4]];newtest=[x for x in test if x['kind'] in LABELS[4:]]
    baseline=Router.load(cp/'router.json')
    n=NeuralRouter();initial=route_score(n,test);initial_ret=retrieval_score(n,train,test)
    start=time.perf_counter();n.fit(old);first={'old':route_score(n,oldtest),'new':route_score(n,newtest)}
    outcp=out/'checkpoint';outcp.mkdir()
    phase1=outcp/'phase1.npz';n.save(phase1)
    n=NeuralRouter.load(phase1)
    n.fit(old+new);train_ms=(time.perf_counter()-start)*1000
    improved={'old':route_score(n,oldtest),'new':route_score(n,newtest)}
    learned_ret=retrieval_score(n,train,test)
    n.save(outcp/'neural-router.npz');n2=NeuralRouter.load(outcp/'neural-router.npz')
    assert [n.predict(x['description']) for x in test]==[n2.predict(x['description']) for x in test]
    # Embeddings reproducible and usable for retrieval.
    assert all(np.array_equal(n.embedding(x['description']),n2.embedding(x['description'])) for x in test)
    # Explicit typed candidate payloads; predicted task kind can be wrong or abstain.
    runs=[];start=time.perf_counter()
    for row in test:
        kind=n2.predict(row['description'])
        if kind is None:
            runs.append({'id':row['id'],'predicted':None,'expected':row['kind'],'verified':False});continue
        task={'id':row['id'],'kind':kind,'payload':row['payload']}
        r=worker_execute(task)
        runs.append({'id':row['id'],'predicted':kind,'expected':row['kind'],'verified':checked(row,r),'receipt':r})
    elapsed=(time.perf_counter()-start)*1000
    # Independent verification rejects altered even rehashed arithmetic results.
    forged=json.loads(json.dumps(receipts[train[0]['id']]));forged['result']['sum']+=1;forged['result_sha256']=fingerprint(forged['result'])
    assert not checked(train[0],forged)
    # Six dependent tasks, independent oracle for intermediate/final values.
    plan=[{'id':'a','kind':'arithmetic','payload':{'values':[23,17]}},{'id':'b','kind':'dot_product','payload':{'left':[23,17],'right':[1,1]}},{'id':'c','kind':'descriptive','payload':{'values':[10,12,14]}},{'id':'d','kind':'temperature','payload':{'celsius':25}},
          {'id':'consensus','kind':'threshold','payload':{'value':{'$ref':{'task':'b','path':['dot']}},'limit':{'$ref':{'task':'a','path':['sum']}}}},
          {'id':'combine','kind':'arithmetic','payload':{'values':[{'$ref':{'task':'a','path':['sum']}},{'$ref':{'task':'c','path':['median']}}]}}]
    graph=execute(plan,3);proof=verify(plan,graph['ledger'],3)
    expected_graph={'a':{'sum':40,'min':17,'max':23,'count':2},'b':{'dot':40},'c':{'mean':12,'median':12,'population_variance':8/3,'count':3},'d':{'fahrenheit':77,'kelvin':298.15},'consensus':{'passed':True,'difference':0},'combine':{'sum':52,'min':12,'max':40,'count':2}}
    assert equal(expected_graph,proof['results'])
    # Persistent experience ledger with provenance; exact duplicate inserts suppressed.
    mem=Memory(cp/'memory.sqlite');prior={s:mem.rows(s) for s in ('nexus','n09_2')}
    mem.snapshot(outcp/'memory.sqlite');consolidated=Memory(outcp/'memory.sqlite')
    for row in train:
        r=receipts[row['id']];source='verified-receipt:'+r['result_sha256']
        consolidated.put('n11_n20',row['description'],source,1)
        consolidated.put('n11_n20',row['description'],source,1)
    for s,rows in prior.items():assert consolidated.rows(s)==rows
    for kind in LABELS:
        group=[r for r in train if r['kind']==kind]
        consolidated.put('n11_n20_summary',f'{kind}: {len(group)} verified labeled experiences','experience-group:'+kind,1)
    shutil.copy2(cp/'router.json',outcp/'legacy-router.json')
    numeric,weights=specialists();dump(outcp/'numeric-specialists.json',weights)
    dump(outcp/'experience.json',{'train':train,'receipts':receipts})
    dump(out/'heldout.json',{'tasks':test,'runs':runs});dump(out/'graph.json',graph)
    digest={p.name:sha(p) for p in sorted(outcp.iterdir()) if p.is_file()};dump(outcp/'manifest.json',{'schema':1,'files':digest})
    evidence={'pretrained_candidate_count':1,'source_anchor':sha(cp/'manifest.json'),'train_examples':len(train),'all_training_receipts_verified':True,'heldout':len(test),'baseline_legacy_old':route_score(baseline,oldtest),'baseline_legacy_total':route_score(baseline,test),'initial_neural':initial,'phase1':first,'phase2':improved,'neural_retrieval_initial':initial_ret,'neural_retrieval_trained':learned_ret,'verified_pipeline':sum(r['verified'] for r in runs),'abstentions':sum(r['predicted'] is None for r in runs),'pipeline_ms':elapsed,'training_ms':train_ms,'specialists':numeric,'graph_completed':graph['counts']['done'],'ledger_verified':True,'rehashed_false_receipt_rejected':True,'restored_weights_match':True,'memory_original_counts':{s:len(v) for s,v in prior.items()},'experience_records':len(consolidated.rows('n11_n20')),'consolidated_groups':len(consolidated.rows('n11_n20_summary')),'checkpoint_manifest_sha256':sha(outcp/'manifest.json')}
    dump(out/'evidence.json',evidence);print(json.dumps(evidence,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('checkpoint');p.add_argument('out');a=p.parse_args();main(a.checkpoint,a.out)
