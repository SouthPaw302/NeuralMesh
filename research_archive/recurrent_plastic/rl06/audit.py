"""Post-run audit; no inference or training."""
import hashlib,json,itertools,statistics as st
from pathlib import Path
import numpy as np
P=Path(__file__).parent
r=json.loads((P/'results.json').read_text())
assert r['completed'] and len(r['training'])==len(r['evaluation'])==18
assert hashlib.sha256((P/'data.npz').read_bytes()).hexdigest()==r['data_sha256']
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for e in r['training']:assert digest(P/e['checkpoint'])==e['checkpoint_sha256']
ds=np.load(P/'data.npz');targets=[set(map(tuple,ds[f'{k}_y'])) for k in ['train','validation','holdout']]
assert [len(t) for t in targets]==[192,32,64] and not any(targets[i]&targets[j] for i,j in [(0,1),(1,2),(0,2)])
prior=np.load(P/'../attractor/data.npz')
older=set(tuple(y) for k in ('train_y','validation_y','holdout_y') for y in prior[k])
assert not (set.union(*targets)&older)
universe=[]
perms=list(itertools.permutations(range(1,5)))
for rows in itertools.product(perms,repeat=4):
 a=np.array(rows)
 if all(len(set(a[:,i]))==4 for i in range(4)):universe.append(a.flatten())
universe=np.array(universe);assert len(universe)==576
for k in ['train','validation','holdout']:
 for x,y,j in zip(ds[k+'_x'],ds[k+'_y'],ds[k+'_strata']):
  mask=x!=0
  assert list((x==0).sum() == np.array([0,1,4,6]))[int(j)] if j!=3 else 6<=sum(~mask)<=8
  q=universe[(universe[:,mask]==x[mask]).all(1)]
  assert len(q)==1 and np.array_equal(q[0],y)
summary={}
for n in [200,600,1200]:
 summary[n]={}
 for a in ['deq','fixed5','fixed1']:
  rows=[e for e in r['evaluation'] if e['updates']==n and e['arm']==a]
  ar={}
  for k in ['identity','easy','medium','hard']:
   v=[e['holdout'][k] for e in rows]
   s={f'{x}_mean':st.mean(q[x] for q in v) for x in ['exact','valid_and_clues','clues_preserved','ms_per_puzzle']}
   s.update(exact_count=sum(q['exact_count'] for q in v),n=sum(q['n'] for q in v),seed_exact={str(e['seed']):q['exact'] for e,q in zip(rows,v)})
   if k!='identity':s['missing_cell_accuracy']=st.mean(q['missing_cell_accuracy'] for q in v)
   if a=='deq':
    batches=[b for q in v for b in q['solver_batches']]
    s.update(converged_batches=sum(b['converged'] for b in batches),solver_batches=len(batches),mean_iteration=st.mean(b['iters'] for b in batches),residual_min=min(b['rel_residual'] for b in batches),residual_max=max(b['rel_residual'] for b in batches))
   ar[k]=s
  ar['mean_training_seconds']=st.mean(e['training_seconds'] for e in rows)
  summary[n][a]=ar
final=summary[1200];positive={a:all(v>=.95 for v in ar['identity']['seed_exact'].values()) and all(v>=.80 for v in ar['easy']['seed_exact'].values()) for a,ar in final.items()}
gain=final['deq']['hard']['exact_mean']-final['fixed5']['hard']['exact_mean']
winners=all(final['deq']['hard']['seed_exact'][k]>v for k,v in final['fixed5']['hard']['seed_exact'].items())
report=dict(checkpoints_verified=18,disjoint_targets=True,disjoint_from_rl03=True,unique_oracle=True,summary=summary,positive_control=positive,hard_gain_pp=100*gain,both_paired_wins=winners,comparative_signal=all(positive.values()) and gain>=.05 and winners,total_s=r['total_s'])
(P/'AUDIT.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='summary'},indent=2))
for n,arm in summary.items():
 for a,v in arm.items():print(n,a,*[f"{v[k]['exact_mean']*100:.2f}" for k in ('identity','easy','medium','hard')],f"{v['hard']['missing_cell_accuracy']*100:.2f}",v['hard'].get('converged_batches'),v['mean_training_seconds'])
