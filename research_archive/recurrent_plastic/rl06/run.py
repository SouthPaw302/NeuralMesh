import sys,itertools,json,time,hashlib
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from experiments.attractor_puzzles.trm.trm_deq import TRMDEQConfig, TRMDEQ_Inner
from experiments.attractor_puzzles.trm.trm import TinyRecursiveReasoningModel_ACTV1Config as TRMConfig, TinyRecursiveReasoningModel_ACTV1_Inner as TRM
P=Path(__file__).parent
torch.set_num_threads(2);torch.set_num_interop_threads(1)
STRATA=['identity','easy','medium','hard']; BUDGETS=[200,600,1200]; SEEDS=[71,83]; ARMS=['deq','fixed5','fixed1']
def dataset():
    perms=list(itertools.permutations(range(1,5)))
    all_boards=[];boards=[]
    for rows in itertools.product(perms,repeat=4):
        a=np.array(rows)
        if not all(len(set(a[:,i]))==4 for i in range(4)):continue
        all_boards.append(a.flatten())
        if not all(len(set(a[y:y+2,x:x+2].flat))==4 for y in (0,2) for x in (0,2)):boards.append(a.flatten())
    all_boards=np.array(all_boards);boards=np.array(boards)
    assert len(all_boards)==576 and len(boards)==288
    rng=np.random.default_rng(20261228);order=rng.permutation(288)
    def build(indices,n):
        xs=[];ys=[];ss=[]
        for ix in indices:
            y=boards[ix]
            for j in range(4):
                for _ in range(n):
                    for tries in range(1000):
                        count=[16,15,12,int(rng.integers(8,11))][j]
                        cols=rng.choice(16,count,replace=False)
                        if (all_boards[:,cols]==y[cols]).all(axis=1).sum()==1:break
                    else:raise RuntimeError("nonunique")
                    x=np.zeros(16,dtype=np.int64);x[cols]=y[cols];xs.append(x);ys.append(y);ss.append(j)
        return tuple(torch.from_numpy(np.array(z)) for z in (xs,ys,ss))
    ds=[build(order[:192],3),build(order[192:224],2),build(order[224:],2)]
    targets=[set(map(tuple,d[1].numpy())) for d in ds]
    assert all(not targets[i]&targets[j] for i,j in [(0,1),(1,2),(0,2)])
    np.savez(P/'data.npz',**{f'{n}_{k}':z for n,d in zip(['train','validation','holdout'],ds) for k,z in zip(['x','y','strata'],d)})
    return ds
def new_model(arm,seed):
    torch.manual_seed(seed)
    c=dict(batch_size=24,seq_len=16,puzzle_emb_ndim=0,puzzle_emb_len=0,num_puzzle_identifiers=1,vocab_size=5,H_cycles=1,L_cycles=5 if arm!='fixed1' else 1,H_layers=0,L_layers=1,hidden_size=32,expansion=2,num_heads=4,pos_encodings='rope',halt_max_steps=1,halt_exploration_prob=0.,forward_dtype='float32')
    return TRMDEQ_Inner(TRMDEQConfig(**c,deq_max_iter=5,deq_min_iter=3,deq_tol=.01,deq_anderson_m=2,deq_anderson_beta=.8,bptt_through=1)) if arm=='deq' else TRM(TRMConfig(**c))
def call(m,x):
    carry=m.reset_carry(torch.ones(len(x),dtype=torch.bool),m.empty_carry(len(x)))
    return m(carry,{'inputs':x,'puzzle_identifiers':torch.zeros(len(x),dtype=torch.long)})[1]
def valid(b):
    a=b.reshape(4,4);w={1,2,3,4}
    return all(set(a[i])==w and set(a[:,i])==w for i in range(4))
def evaluate(m,data,arm):
    m.eval();xs,ys,ss=data;out={}
    for j,k in enumerate(STRATA):
        x=xs[ss==j];y=ys[ss==j];pred=[];stats=[];t=time.perf_counter()
        with torch.no_grad():
            for a in x.split(24):
                pred.append(call(m,a).argmax(-1))
                if arm=='deq':stats.append(m.inner_deq._last_info.copy())
        elapsed=time.perf_counter()-t;p=torch.cat(pred);holes=x==0;known=~holes
        out[k]=dict(n=len(x),exact_count=int((p==y).all(1).sum()),exact=float((p==y).all(1).float().mean()),missing_cell_accuracy=float((p[holes]==y[holes]).float().mean()) if holes.any() else None,clues_preserved=float((p[known]==x[known]).float().mean()),valid_and_clues=float(np.mean([valid(b) and np.all((a==0)|(a==b)) for b,a in zip(p.numpy(),x.numpy())])),ms_per_puzzle=1000*elapsed/len(x))
        if stats:out[k].update(solver_batches=stats,mean_batch_iterations=float(np.mean([s['iters'] for s in stats])),batch_convergence_rate=float(np.mean([s['converged'] for s in stats])))
    return out
def save(x): (P/'results.json').write_text(json.dumps(x,indent=2))
if __name__=='__main__':
    t0=time.perf_counter();data=dataset();result=dict(torch_version=torch.__version__,data_sha256=hashlib.sha256((P/'data.npz').read_bytes()).hexdigest(),training=[],evaluation=[],completed=False)
    save(result)
    for si,seed in enumerate(SEEDS):
        arms=ARMS if si==0 else ARMS[::-1]
        for arm in arms:
            m=new_model(arm,seed).train();opt=torch.optim.AdamW(m.parameters(),lr=.001,weight_decay=.01)
            g=torch.Generator().manual_seed(seed*100+7);t=time.perf_counter();tr=[]
            for step in range(1,BUDGETS[-1]+1):
                if time.perf_counter()-t0>440:raise TimeoutError('preregister CPU time cap')
                idx=torch.randint(len(data[0][0]),(24,),generator=g);x,y,_=(z[idx] for z in data[0])
                opt.zero_grad(set_to_none=True);loss=F.cross_entropy(call(m,x).reshape(-1,5),y.reshape(-1))
                if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
                loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.);opt.step()
                if step%50==0:tr.append([step,float(loss.detach())])
                if step in BUDGETS:
                    filename=f'{arm}-{seed}-{step}.pt';torch.save(m.state_dict(),P/filename)
                    entry=dict(seed=seed,arm=arm,updates=step,params=sum(p.numel() for p in m.parameters()),training_seconds=time.perf_counter()-t,training_loss=tr.copy(),checkpoint_sha256=hashlib.sha256((P/filename).read_bytes()).hexdigest(),checkpoint=filename)
                    result['training'].append(entry);save(result);print('TRAIN',seed,arm,step,entry['training_seconds'],tr[-1],flush=True)
    # Holdouts are first consumed only after all 18 frozen checkpoints exist.
    for e in result['training']:
        if time.perf_counter()-t0>470:raise TimeoutError('evaluation cap')
        m=new_model(e['arm'],e['seed']);m.load_state_dict(torch.load(P/e['checkpoint'],weights_only=True))
        row={k:e[k] for k in ['seed','arm','updates','params','checkpoint_sha256','training_seconds']}
        row.update(validation=evaluate(m,data[1],e['arm']),holdout=evaluate(m,data[2],e['arm']))
        result['evaluation'].append(row);save(result);print('EVAL',e['seed'],e['arm'],e['updates'],{k:v['exact_count'] for k,v in row['holdout'].items()},flush=True)
    result['completed']=True;result['total_s']=time.perf_counter()-t0;save(result)
