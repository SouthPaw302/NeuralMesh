import os, sys, itertools, json, time, argparse, hashlib
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from experiments.attractor_puzzles.trm.trm_deq import TRMDEQConfig, TRMDEQ_Inner
from experiments.attractor_puzzles.trm.trm import TinyRecursiveReasoningModel_ACTV1Config as TRMConfig, TinyRecursiveReasoningModel_ACTV1_Inner as TRM
P=Path(__file__).parent
torch.set_num_threads(2); torch.set_num_interop_threads(1)
def make_data():
    perms=list(itertools.permutations(range(1,5)))
    boards=[]
    for rows in itertools.product(perms,repeat=4):
        a=np.array(rows)
        if all(len(set(a[:,i]))==4 for i in range(4)) and all(len(set(a[y:y+2,x:x+2].flat))==4 for y in (0,2) for x in (0,2)):
            boards.append(a.flatten())
    boards=np.array(boards)
    assert len(boards)==288
    rng=np.random.default_rng(20261227)
    order=rng.permutation(len(boards))
    def build(indices, n):
        xs=[];ys=[]
        for ix in indices:
            y=boards[ix]
            for _ in range(n):
                for tries in range(1000):
                    cols=rng.choice(16,int(rng.integers(6,10)),replace=False)
                    if (boards[:,cols]==y[cols]).all(axis=1).sum()==1:break
                else:raise RuntimeError("unique clue generation failed")
                x=np.zeros(16,dtype=np.int64);x[cols]=y[cols]
                xs.append(x);ys.append(y)
        return torch.from_numpy(np.array(xs)),torch.from_numpy(np.array(ys))
    data=[build(order[:192],3),build(order[192:224],2),build(order[224:],2)]
    assert len(set(map(tuple,data[0][1].numpy())) & set(map(tuple,data[2][1].numpy())))==0
    np.savez(P/'data.npz',train_x=data[0][0],train_y=data[0][1],validation_x=data[1][0],validation_y=data[1][1],holdout_x=data[2][0],holdout_y=data[2][1])
    return data
def new_model(arm, seed):
    torch.manual_seed(seed)
    config=dict(batch_size=24,seq_len=16,puzzle_emb_ndim=0,puzzle_emb_len=0,num_puzzle_identifiers=1,vocab_size=5,H_cycles=1,L_cycles=5 if arm!='fixed1' else 1,H_layers=0,L_layers=1,hidden_size=32,expansion=2,num_heads=4,pos_encodings='rope',halt_max_steps=1,halt_exploration_prob=0.,forward_dtype='float32')
    if arm=='deq':
        return TRMDEQ_Inner(TRMDEQConfig(**config,deq_max_iter=5,deq_min_iter=3,deq_tol=.01,deq_anderson_m=2,deq_anderson_beta=.8,bptt_through=1))
    return TRM(TRMConfig(**config))
def call(model,x):
    carry=model.reset_carry(torch.ones(len(x),dtype=torch.bool),model.empty_carry(len(x)))
    return model(carry,{"inputs":x,"puzzle_identifiers":torch.zeros(len(x),dtype=torch.long)})[1]
def valid(b):
    a=b.reshape(4,4)
    want={1,2,3,4}
    return all(set(a[i])==want and set(a[:,i])==want for i in range(4)) and all(set(a[y:y+2,x:x+2].flat)==want for y in (0,2) for x in (0,2))
def evaluate(model, data, arm):
    model.eval();xs,ys=data
    lst=[];stats=[];t=time.perf_counter()
    with torch.no_grad():
        for x in xs.split(24):
            lst.append(call(model,x).argmax(dim=-1))
            if arm=='deq':stats.append(model.inner_deq._last_info.copy())
    duration=time.perf_counter()-t
    p=torch.cat(lst)
    holes=xs==0;known=~holes
    result=dict(n=len(xs),exact=float((p==ys).all(1).float().mean()),missing_cell_accuracy=float((p[holes]==ys[holes]).float().mean()),clues_preserved=float((p[known]==xs[known]).float().mean()),valid_board=float(np.mean([valid(b) for b in p.numpy()])),valid_and_clues=float(np.mean([valid(b) and np.all((x==0)|(x==b)) for b,x in zip(p.numpy(),xs.numpy())])),ms_per_puzzle=1000*duration/len(xs))
    if stats: result.update(solver_batches=stats,mean_batch_iterations=float(np.mean([s['iters'] for s in stats])),batch_convergence_rate=float(np.mean([s['converged'] for s in stats])))
    return result
if __name__=='__main__':
    data=make_data()
    results=[]
    t0=time.perf_counter()
    for seed in [17,29,43]:
        # rotate order to lessen warmup bias
        arms=['deq','fixed5','fixed1']; arms=arms[[17,29,43].index(seed):]+arms[:[17,29,43].index(seed)]
        for arm in arms:
            m=new_model(arm,seed); m.train()
            opt=torch.optim.AdamW(m.parameters(),lr=.001,weight_decay=.01)
            g=torch.Generator().manual_seed(seed*100+7)
            t=time.perf_counter();traces=[]
            for step in range(200):
                idx=torch.randint(len(data[0][0]),(24,),generator=g);x,y=(z[idx] for z in data[0])
                opt.zero_grad(set_to_none=True)
                loss=F.cross_entropy(call(m,x).reshape(-1,5),y.reshape(-1))
                if not torch.isfinite(loss):raise RuntimeError("Nonfinite loss")
                loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1)
                opt.step()
                if step%25==0 or step==199:traces.append([step,float(loss.detach())])
            train_s=time.perf_counter()-t
            result=dict(seed=seed,arm=arm,params=sum(p.numel() for p in m.parameters()),train_s=train_s,training_loss=traces,validation=evaluate(m,data[1],arm),holdout=evaluate(m,data[2],arm))
            torch.save(m.state_dict(),P/f'{arm}-{seed}.pt')
            results.append(result)
            (P/'results.json').write_text(json.dumps(dict(results=results,total_s=time.perf_counter()-t0,data_sha256=hashlib.sha256((P/'data.npz').read_bytes()).hexdigest(),torch_version=torch.__version__),indent=2))
            print(json.dumps({k:v for k,v in result.items() if k!='training_loss'}),flush=True)
