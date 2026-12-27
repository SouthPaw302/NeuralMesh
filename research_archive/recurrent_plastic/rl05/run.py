from pathlib import Path
import hashlib,json,sys,time,types,random,argparse
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
ROOT=Path(__file__).resolve().parent
UP=ROOT.parent/'plastic'/'upstream'
pkg=types.ModuleType('models');pkg.__path__=[str(UP/'models')];sys.modules['models']=pkg
from models.cells.ctm import ContinuousThoughtMachineCell
from models.cells.rnn import RNNCell,PlasticRNNCell
P=json.loads((ROOT/'protocol.json').read_text())
torch.set_num_threads(2);torch.set_num_interop_threads(1)
# Feature layout: 4 symbol indicators, 2 label slots, support/query/idle flags.
def batch(rng,B,balanced=False):
    x=np.zeros((18,B,9),np.float32); y=np.full((18,B),-100,np.int64);kind=np.full((18,B),-1,np.int64)
    if balanced:
        assert B%4==0
        m=np.repeat(np.array([[0,0],[0,1],[1,0],[1,1]]),B//4,axis=0);rng.shuffle(m)
    else:m=rng.integers(0,2,size=(B,2))
    for b,bits in enumerate(m):
        pos=0
        def event(branch,symbol,typ):
            nonlocal pos
            lab=int(bits[branch]^symbol);x[pos,b,branch*2+symbol]=1
            if typ==0:
                x[pos,b,4+lab]=1;x[pos,b,6]=1
            else:x[pos,b,7]=1
            y[pos,b]=lab;kind[pos,b]=typ;pos+=1
        def idle(n):
            nonlocal pos
            x[pos:pos+n,b,8]=1;pos+=n
        for _ in range(2):
            for j in rng.permutation(2):event(0,int(j),0)
        d=int(rng.integers(3));idle(d)
        for j in rng.permutation(2):event(0,int(j),1)
        idle(2-d)
        for _ in range(2):
            for j in rng.permutation(2):event(1,int(j),0)
        d=int(rng.integers(3));idle(d)
        for j in rng.permutation(2):event(0,int(j),2)
        for j in rng.permutation(2):event(1,int(j),3)
        idle(2-d)
        assert pos==18
    assert np.all(x[:,:,4:6][kind!=0]==0)
    return torch.from_numpy(x),torch.from_numpy(y),torch.from_numpy(kind)
def flipped(x,y,k):
    fx=x.clone();fy=y.clone();fx[:,:,4:6]=fx[:,:,4:6].flip(-1);fy[k>=0]=1-fy[k>=0]
    assert torch.equal(fx[:,:,4:6][k!=0],x[:,:,4:6][k!=0])
    return fx,fy
def oracle(x,k):
    pred=torch.full_like(k,-100)
    for b in range(x.shape[1]):
        mem={}
        for t in range(len(x)):
            typ=int(k[t,b]); sym=int(x[t,b,:4].argmax())
            if typ==0:mem[sym]=int(x[t,b,4:6].argmax())
            if typ>=0:pred[t,b]=mem[sym]
    return pred
class Net(nn.Module):
    def __init__(self,name,h):
        super().__init__();self.name=name
        if name in ('ctm','plastic_ctm'):
            self.cell=ContinuousThoughtMachineCell(9,h,4,0,plastic=name=='plastic_ctm',nlm_init_identity=True)
        elif name=='plastic_rnn':self.cell=PlasticRNNCell(9,h,rule='hebb')
        else:self.cell=RNNCell(9,h)
        self.head=nn.Linear(h,2)
    def forward(self,x,ablate=False):
        state=self.cell.initialize_state();ys=[]
        for t in range(len(x)):
            if ablate and self.name=='plastic_ctm':
                old=self.cell.plastic;self.cell.plastic=False;z,state=self.cell(x[t],state);self.cell.plastic=old
            else:
                if ablate and self.name=='plastic_rnn':state=(state[0],torch.zeros_like(state[1]))
                z,state=self.cell(x[t],state)
            ys.append(self.head(z))
        return torch.stack(ys)
def measure(net,seed,ablate=False):
    net.eval();rng=np.random.default_rng(seed);counts=np.zeros(4);correct=np.zeros(4); flipcorrect=0; flipsensitive=0; flipcount=0; ora=0; oracount=0
    start=time.monotonic()
    with torch.no_grad():
        for _ in range(P['heldout_episodes']//32):
            x,y,k=batch(rng,32,True); fx,fy=flipped(x,y,k)
            pred=net(x,ablate).argmax(-1); fpr=net(fx,ablate).argmax(-1)
            mask=k>0;flipcorrect+=int(((pred==y)&(fpr==fy)&mask).sum());flipsensitive+=int(((pred!=fpr)&mask).sum());flipcount+=int(mask.sum())
            for i in range(4):
                mask=k==i;correct[i]+=int(((pred==y)&mask).sum())+int(((fpr==fy)&mask).sum());counts[i]+=2*int(mask.sum())
            mask=k>=0;ora+=int(((oracle(x,k)==y)&mask).sum())+int(((oracle(fx,k)==fy)&mask).sum());oracount+=2*int(mask.sum())
    elapsed=time.monotonic()-start
    out=dict(zip(('support_copy','A_immediate','A_retention','B_after_switch'),(correct/counts).tolist()))
    out.update(mean_association=float(correct[1:].sum()/counts[1:].sum()),flip_both_correct=flipcorrect/flipcount,flip_prediction_sensitive=flipsensitive/flipcount,oracle=ora/oracount,copy_labels=int(counts[0]),association_labels=int(counts[1:].sum()),test_seconds=elapsed)
    assert out['oracle']==1.0
    return out
def main():
    out=ROOT/'results';out.mkdir(exist_ok=True)
    for seed,ts in zip(P['training_seeds'],P['holdout_seeds']):
        for name,w in P['arms'].items():
            random.seed(seed);torch.manual_seed(seed);rng=np.random.default_rng(seed)
            net=Net(name,w);x,y,k=batch(rng,P['batch']);net(x);n=sum(p.numel() for p in net.parameters())
            opt=torch.optim.Adam(net.parameters(),lr=P['adam_lr']);losses=[];t=0.
            start=time.monotonic()
            for step in range(1,max(P['ladder_steps'])+1):
                net.train();x,y,k=batch(rng,P['batch']);opt.zero_grad();z=net(x)
                lq=F.cross_entropy(z[k>0],y[k>0]);ls=F.cross_entropy(z[k==0],y[k==0]);loss=lq+P['support_copy_loss_weight']*ls
                loss.backward();nn.utils.clip_grad_norm_(net.parameters(),P['clip']);opt.step();losses.append(float(loss.detach()))
                if step in P['ladder_steps']:
                    t+=time.monotonic()-start
                    ck=out/f'{name}-{seed}-{step}.pt';torch.save(net.state_dict(),ck)
                    result={'arm':name,'seed':seed,'test_seed':ts,'step':step,'parameters':n,'training_seconds_cumulative':t,'loss_last50':float(np.mean(losses[-50:])),'checkpoint_sha256':hashlib.sha256(ck.read_bytes()).hexdigest(),'holdout':measure(net,ts),'ablation':measure(net,ts,True) if name.startswith('plastic') else None}
                    (out/f'{name}-{seed}-{step}.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True);start=time.monotonic()
if __name__=='__main__':main()
