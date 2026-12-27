from pathlib import Path
import hashlib, importlib, itertools, json, os, sys, time, types, random, argparse
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
ROOT=Path(__file__).resolve().parent
UP=ROOT/'upstream'
# Avoid import of unrelated whole-repo dependencies. Exact upstream cell modules remain unmodified.
pkg=types.ModuleType('models'); pkg.__path__=[str(UP/'models')]; sys.modules['models']=pkg
from models.cells.ctm import ContinuousThoughtMachineCell
from models.cells.rnn import RNNCell,PlasticRNNCell

P=json.loads((ROOT/'protocol.json').read_text())
torch.set_num_threads(2);torch.set_num_interop_threads(1)
PMS=list(itertools.permutations(range(4)))
combos=list(itertools.product(range(len(PMS)),repeat=2))
np.random.default_rng(P['split_seed']).shuffle(combos)
n=round(len(combos)*P['holdout_fraction']); heldout=combos[:n]; training=combos[n:]
assert not set(heldout)&set(training)

def batch(rng,pairs,B):
    # sequence time first, then batch; identity 8, label 4, support flag 1.
    x=np.zeros((20,B,13),np.float32);y=np.full((20,B),-100,np.int64)
    for b,c in enumerate(rng.integers(len(pairs),size=B)):
        ia,ib=pairs[c]; maps=[PMS[ia],PMS[ib]]
        pos=0
        for branch,support in [(0,True),(0,False),(1,True),(0,False),(1,False)]:
            for k in rng.permutation(4):
                lab=maps[branch][k]
                x[pos,b,branch*4+k]=1
                if support: x[pos,b,8+lab]=1;x[pos,b,12]=1
                else:y[pos,b]=lab
                pos+=1
    assert np.all(x[:,:,8:12][y!=-100]==0)
    return torch.from_numpy(x),torch.from_numpy(y)

class Net(nn.Module):
    def __init__(self,name,h):
        super().__init__();self.name=name
        if name in ['ctm','plastic_ctm']:
            self.cell=ContinuousThoughtMachineCell(13,h,4,0,plastic=name=='plastic_ctm',nlm_init_identity=True)
        elif name=='plastic_rnn':self.cell=PlasticRNNCell(13,h,rule='hebb')
        else:self.cell=RNNCell(13,h)
        self.head=nn.Linear(h,4)
    def forward(self,x,ablate=False,return_state=False):
        state=self.cell.initialize_state();ys=[]
        for t in range(len(x)):
            # Preserve synchronization readout/history; remove only its feedback via the fast weight.
            if ablate and self.name=='plastic_ctm':
                original=self.cell.plastic;self.cell.plastic=False
                z,state=self.cell(x[t],state);self.cell.plastic=original
            else:
                if ablate and self.name=='plastic_rnn':
                    state=(state[0],torch.zeros_like(state[1]))
                z,state=self.cell(x[t],state)
            ys.append(self.head(z))
        return (torch.stack(ys),state) if return_state else torch.stack(ys)

def metrics(net,seed,B=256,ablate=False):
    net.eval(); rng=np.random.default_rng(seed); corr=np.zeros(3); norm=[]; start=time.monotonic()
    all_pred=[]
    with torch.no_grad():
        for offset in range(0,B,32):
            x,y=batch(rng,heldout,min(32,B-offset));z,st=net(x,ablate,True);pred=z.argmax(-1)
            for i,idx in enumerate([slice(4,8),slice(12,16),slice(16,20)]):corr[i]+=(pred[idx]==y[idx]).sum().item()
            if net.name in ('plastic_ctm','plastic_rnn'):norm.append(st[-1].norm().item())
            all_pred.extend((pred[y!=-100]==y[y!=-100]).flatten().tolist())
    d=dict(zip(['A_immediate','A_retention','B_after_switch'],(corr/(4*B)).tolist()));d['mean']=float(corr.mean()/(4*B));d['test_seconds']=time.monotonic()-start;d['fast_state_norm']=float(np.mean(norm)) if norm else None
    return d

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--arms',nargs='+',default=list(P['arms'])); args=ap.parse_args()
    out=ROOT/'results';out.mkdir(exist_ok=True)
    for seed,ts in zip(P['training_seeds'], P['test_seeds']):
        for name in args.arms:
            target=out/f'{name}-{seed}.json'
            if target.exists():continue
            random.seed(seed);torch.manual_seed(seed);rng=np.random.default_rng(seed);net=Net(name,P['arms'][name])
            x,y=batch(rng,training,32);net(x);params=sum(p.numel() for p in net.parameters())
            opt=torch.optim.Adam(net.parameters(),lr=P['training']['adam_lr']);start=time.monotonic();losses=[]
            for step in range(P['training']['steps']):
                x,y=batch(rng,training,P['training']['batch_size']);opt.zero_grad();z=net(x);loss=F.cross_entropy(z.reshape(-1,4),y.reshape(-1),ignore_index=-100)
                loss.backward();nn.utils.clip_grad_norm_(net.parameters(),10);opt.step();losses.append(float(loss.detach()))
                if step%55==54: print(name,seed,step+1,round(np.mean(losses[-55:]),4),flush=True)
            train_seconds=time.monotonic()-start
            r={'arm':name,'seed':seed,'test_seed':ts,'parameters':params,'train_seconds':train_seconds,'loss_first':float(np.mean(losses[:20])),'loss_last':float(np.mean(losses[-20:])), 'holdout':metrics(net,ts,P['holdout_episodes_per_seed']), 'ablation':metrics(net,ts,P['holdout_episodes_per_seed'],True) if name.startswith('plastic') else None}
            # Inference-time state only. Checkpoint includes outer learned weights, not episode traces.
            ckpt=out/f'{name}-{seed}.pt';torch.save(net.state_dict(),ckpt);r['checkpoint_sha256']=hashlib.sha256(ckpt.read_bytes()).hexdigest();target.write_text(json.dumps(r,indent=2));print(json.dumps(r),flush=True)
if __name__=='__main__':main()
