import os
os.environ.setdefault("OMP_NUM_THREADS","2")
os.environ.setdefault("MKL_NUM_THREADS","2")
import sys, pathlib, time, hashlib, json, random
import numpy as np
import torch
import torch.nn.functional as F
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"upstream"))
from models.recursive_reasoning.trm import TinyRecursiveReasoningModel_ACTV1Config, TinyRecursiveReasoningModel_ACTV1_Inner
torch.set_num_threads(2);torch.set_num_interop_threads(1)
SEEDS=[7301,7302,7303]
CFG=dict(batch_size=32,seq_len=10,num_puzzle_identifiers=1,vocab_size=16,
 H_cycles=1,L_cycles=2,H_layers=0,L_layers=2,hidden_size=32,expansion=2.0,num_heads=4,
 pos_encodings="learned",halt_max_steps=3,halt_exploration_prob=0,forward_dtype="float32",mlp_t=False,puzzle_emb_len=0)
def generate(seed):
    rng=np.random.default_rng(seed); seen=set(); splits={}
    for name,count,hops in [("train",2048,[2,3]),("iid",512,[2,3]),("ood",512,[4,5])]:
        xs=[]; ys=[]
        while len(xs)<count:
            p=rng.permutation(8).tolist();s=int(rng.integers(8)); h=int(rng.choice(hops)); key=tuple(p)+(s,h)
            if key in seen:continue
            seen.add(key)
            y=s
            for _ in range(h):y=p[y]
            powered=np.linalg.matrix_power(np.eye(8,dtype=np.int64)[p],h)
            assert int(powered[s].argmax())==y
            xs.append([s,8+h]+p);ys.append(y)
        splits[name]=(torch.tensor(xs),torch.tensor(ys))
    return splits
def new_carry(model,n):
    return model.reset_carry(torch.ones(n,dtype=torch.bool),model.empty_carry(n))
def batch(x):return {"inputs":x,"puzzle_identifiers":torch.zeros(x.shape[0],dtype=torch.long)}
def score(model,x,y,recur):
    model.eval();correct=np.zeros(3);loss=np.zeros(3);t0=time.perf_counter()
    with torch.inference_mode():
        for i in range(0,len(x),64):
            a=x[i:i+64];b=y[i:i+64];c=new_carry(model,len(a))
            for d in range(3):
                if not recur:c=new_carry(model,len(a))
                c,out,_=model(c,batch(a));out=out[:,0,:8]
                correct[d]+=(out.argmax(-1)==b).sum().item()
                loss[d]+=F.cross_entropy(out,b,reduction="sum").item()
    return {"correct":[int(v) for v in correct],"accuracy":(correct/len(x)).tolist(),"loss":(loss/len(x)).tolist(),"n":len(x),"seconds":time.perf_counter()-t0}
def train(seed,splits,recur):
    torch.manual_seed(seed)
    model=TinyRecursiveReasoningModel_ACTV1_Inner(TinyRecursiveReasoningModel_ACTV1Config(**CFG))
    nparams=sum(p.numel() for p in model.parameters())
    opts=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01)
    x,y=splits["train"]; rng=torch.Generator().manual_seed(seed+4321)
    model.train();start=time.perf_counter(); losses=[]; updates=0
    for epoch in range(3):
        idx=torch.randperm(len(x),generator=rng);epoch_loss=0
        for ii in idx.split(32):
            a=x[ii];b=y[ii];c=new_carry(model,len(a))
            for d in range(3):
                if not recur:c=new_carry(model,len(a))
                opts.zero_grad(set_to_none=True)
                c,out,_=model(c,batch(a)); loss=F.cross_entropy(out[:,0,:8],b); loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);opts.step();updates+=1
                epoch_loss+=loss.item()
        losses.append(epoch_loss/(len(x)/32*3));print(seed,recur,epoch,losses[-1],flush=True)
    train_time=time.perf_counter()-start
    results={k:score(model,*v,recur) for k,v in splits.items() if k!="train"}
    name="recurrent" if recur else "reset_control"
    torch.save(model.state_dict(),ROOT/f"weights-{seed}-{name}.pt")
    return dict(seed=seed,arm=name,params=nparams,updates=updates,forward_calls=updates*3,
                train_seconds=train_time,train_losses=losses,results=results)
def main():
    r={"schema":"TRM-CPU-QUALIFICATION-v1","source":"c01103738605ba39d1430519b1ee0c62f4c707f8","config":CFG,"torch":torch.__version__,"threads":torch.get_num_threads(),"splits":{},"runs":[]}
    for i,seed in enumerate(SEEDS):
        spl=generate(seed);r["splits"][seed]={k:hashlib.sha256(a.numpy().tobytes()+b.numpy().tobytes()).hexdigest() for k,(a,b) in spl.items()}
        for recur in ([True,False] if i%2==0 else [False,True]):
            rr=train(seed,spl,recur);r["runs"].append(rr);print(json.dumps(rr),flush=True)
            (ROOT/"results.json").write_text(json.dumps(r,indent=2))
    print("COMPLETE",flush=True)
if __name__=="__main__":main()
