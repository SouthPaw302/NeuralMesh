from pathlib import Path
import hashlib,json,statistics
root=Path(__file__).resolve().parent
p=json.loads((root/'protocol.json').read_text())
D={};keys=('support_copy','A_immediate','A_retention','B_after_switch','mean_association','flip_both_correct','flip_prediction_sensitive','test_seconds')
for a in p['arms']:
    D[a]={}
    for step in p['ladder_steps']:
        rows=[]
        for s,t in zip(p['training_seeds'],p['holdout_seeds']):
            name=f'{a}-{s}-{step}';r=json.loads((root/'results'/f'{name}.json').read_text())
            assert (r['arm'],r['step'],r['seed'],r['test_seed'])==(a,step,s,t)
            assert hashlib.sha256((root/'results'/f'{name}.pt').read_bytes()).hexdigest()==r['checkpoint_sha256']
            for fld in ('holdout','ablation'):
                x=r[fld]
                if x is None:continue
                assert x['oracle']==1 and x['association_labels']==128*2*6 and x['copy_labels']==128*2*8
                assert abs(statistics.mean(x[k] for k in ['A_immediate','A_retention','B_after_switch'])-x['mean_association'])<1e-9
                assert all(0<=x[k]<=1 for k in keys if k!='test_seconds')
            rows.append(r)
        D[a][step]={'parameters':rows[0]['parameters'],'seeds':rows,'mean_holdout':{k:statistics.mean(r['holdout'][k] for r in rows) for k in keys},'mean_ablation':{k:statistics.mean(r['ablation'][k] for r in rows) for k in keys} if rows[0]['ablation'] else None}
last=max(p['ladder_steps'])
def pos_gate(r):
    h=r['holdout']
    return h['support_copy']>=.9 and h['A_immediate']>=.7 and h['A_retention']>=.6 and h['mean_association']>=.7
positive={a:all(pos_gate(r) for r in d[last]['seeds']) for a,d in D.items()}
plastic_advantage={}
for a,c in [('plastic_ctm','ctm'),('plastic_rnn','rnn')]:
    plastic_advantage[a]=all(r['holdout']['mean_association']-q['holdout']['mean_association']>=.05 and r['holdout']['mean_association']-r['ablation']['mean_association']>=.05 for r,q in zip(D[a][last]['seeds'],D[c][last]['seeds']))
res={'status':'PASS_ARTIFACT_INTEGRITY_NOT_PROMOTION','count':24,'summary':D,'positive_learning_gate':positive,'plastic_advantage_gate':plastic_advantage}
(root/'audit.json').write_text(json.dumps(res,indent=2))
for a,steps in D.items():
    print(a)
    for step,v in steps.items():
        h=v['mean_holdout'];ab=v['mean_ablation']
        print(step, 'copy/A/ret/B/mean/flip sensitivity',*[round(h[k]*100,2) for k in keys[:5]],round(h['flip_prediction_sensitive']*100,2),'ablation mean',round(ab['mean_association']*100,2) if ab else None)
print(positive,plastic_advantage)
