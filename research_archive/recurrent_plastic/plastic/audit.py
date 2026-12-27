import json,hashlib,pathlib, statistics
root=pathlib.Path(__file__).resolve().parent
p=json.loads((root/'protocol.json').read_text())
res={}
for a in p['arms']:
    r=[]
    for s,ts in zip(p['training_seeds'],p['test_seeds']):
        f=root/'results'/f'{a}-{s}.json'; v=json.loads(f.read_text())
        assert v['arm']==a and v['seed']==s and v['test_seed']==ts
        ck=root/'results'/f'{a}-{s}.pt'; assert hashlib.sha256(ck.read_bytes()).hexdigest()==v['checkpoint_sha256']
        for q in ['holdout','ablation']:
            if v[q] is not None:
                d=v[q]; assert all(0<=d[i]<=1 for i in ('A_immediate','A_retention','B_after_switch','mean'))
                assert abs(statistics.mean(d[i] for i in ('A_immediate','A_retention','B_after_switch'))-d['mean'])<1e-12
        r.append(v)
    res[a]={'parameters':r[0]['parameters'],'seeds':p['training_seeds'],'mean_test':{k:statistics.mean(x['holdout'][k] for x in r) for k in ['A_immediate','A_retention','B_after_switch','mean','test_seconds']},'mean_ablation':{k:statistics.mean(x['ablation'][k] for x in r) for k in ['A_immediate','A_retention','B_after_switch','mean','test_seconds']} if r[0]['ablation'] else None,'sum_training_seconds':sum(x['train_seconds'] for x in r)}
out={'status':'PASS_ARTIFACT_INTEGRITY_NOT_SCIENTIFIC_QUALIFICATION','result_count':8,'summary':res}
(root/'audit.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
