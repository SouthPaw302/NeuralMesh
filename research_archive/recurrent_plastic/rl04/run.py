import os,sys,pathlib,json,time,hashlib
os.environ.setdefault("OMP_NUM_THREADS","2");os.environ.setdefault("MKL_NUM_THREADS","2")
import numpy as np
import torch
import torch.nn.functional as F
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"trm"/"upstream"))
from models.recursive_reasoning.trm import TinyRecursiveReasoningModel_ACTV1Config,TinyRecursiveReasoningModel_ACTV1_Inner
torch.set_num_threads(2);torch.set_num_interop_threads(1)
SEEDS=[7401,7402];RUNGS=[198,600,1200]
CFG=dict(batch_size=32,seq_len=10,num_puzzle_identifiers=1,vocab_size=16,H_cycles=1,L_cycles=2,H_layers=0,L_layers=2,hidden_size=32,expansion=2.,num_heads=4,pos_encodings="learned",halt_max_steps=3,halt_exploration_prob=0,forward_dtype="float32",mlp_t=False,puzzle_emb_len=0)
TASKS=("direct","onehop","twohop","ood")
def generate(seed):
    rng=np.random.default_rng(seed);used=set();splits={}
    for split in ["train","dev","holdout"]:
        splits[split]={}
        for task in TASKS:
            if split=="train" and task=="ood":continue
            n=2048 if split=="train" else 256
            xs=[];ys=[]
            while len(xs)<n:
                if task=="ood":
                    perm=rng.permutation(8);p=np.empty(8,dtype=int);p[perm]=np.roll(perm,-1)
                else:p=rng.permutation(8)
                k=tuple(p)
                if k in used:continue
                used.add(k)
                start=0 if task=="direct" else int(rng.integers(8))
                hop=1 if task in ["direct","onehop"] else 2 if task=="twohop" else int(rng.integers(3,5))
                y=start
                for _ in range(hop):y=int(p[y])
                assert int(np.linalg.matrix_power(np.eye(8,dtype=np.int64)[p],hop)[start].argmax())==y
                xs.append([start,8+hop]+list(p));ys.append(y)
            splits[split][task]=(torch.tensor(xs),torch.tensor(ys))
    return splits
def carry(m,n):return m.reset_carry(torch.ones(n,dtype=torch.bool),m.empty_carry(n))
def batch(x):return {"inputs":x,"puzzle_identifiers":torch.zeros(len(x),dtype=torch.long)}
def model(seed):
    torch.manual_seed(seed);return TinyRecursiveReasoningModel_ACTV1_Inner(TinyRecursiveReasoningModel_ACTV1Config(**CFG))
def score(m,entries,recur):
    m.eval();result={}
    with torch.inference_mode():
        for task,(x,y) in entries.items():
            correct=[0,0,0];loss=[0.,0.,0.];start=time.perf_counter()
            for a,b in zip(x.split(64),y.split(64)):
                c=carry(m,len(a))
                for d in range(3):
                    if not recur:c=carry(m,len(a))
                    c,out,_=m(c,batch(a));out=out[:,0,:8]
                    correct[d]+=int((out.argmax(-1)==b).sum());loss[d]+=F.cross_entropy(out,b,reduction="sum").item()
            result[task]={"correct":correct,"n":len(x),"accuracy":[v/len(x) for v in correct],"loss":[v/len(x) for v in loss],"seconds":time.perf_counter()-start}
    return result
def train(seed,splits,recur,results):
    arm="recurrent" if recur else "reset_control";m=model(seed)
    assert sum(p.numel() for p in m.parameters())==58754
    opt=torch.optim.AdamW(m.parameters(),lr=.001,weight_decay=.01); rng=torch.Generator().manual_seed(seed+5444)
    m.train();updates=0;t0=time.perf_counter();train_sec=0.;loss_rung=[]
    for step in range(400):
        if step<66:tasks=["direct"]*32
        else:tasks=["direct"]*10+["onehop"]*11+["twohop"]*11
        # Exactly same data stream in both arms; sampling indices with replacement.
        ax=[];ay=[]
        for task in tasks:
            x,y=splits["train"][task];i=int(torch.randint(len(x),(1,),generator=rng));ax.append(x[i]);ay.append(y[i])
        x=torch.stack(ax);y=torch.stack(ay);order=torch.randperm(len(x),generator=rng);x=x[order];y=y[order]
        c=carry(m,len(x))
        for _ in range(3):
            if not recur:c=carry(m,len(x))
            opt.zero_grad(set_to_none=True);c,out,_=m(c,batch(x));loss=F.cross_entropy(out[:,0,:8],y)
            loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.0);opt.step();updates+=1;loss_rung.append(loss.item())
        if updates in RUNGS:
            train_sec+=time.perf_counter()-t0;name=f"weights-{seed}-{arm}-{updates}.pt"
            torch.save(m.state_dict(),ROOT/name)
            entry={"seed":seed,"arm":arm,"updates":updates,"calls":updates*3,"parameters":58754,"checkpoint":name,"train_seconds_cumulative":train_sec,"mean_recent_train_loss":float(np.mean(loss_rung)),"dev":score(m,splits["dev"],recur)}
            results["runs"].append(entry);write(results);print(json.dumps(entry),flush=True);loss_rung=[];m.train();t0=time.perf_counter()
def write(r):
    temp=ROOT/"results.tmp";temp.write_text(json.dumps(r,indent=2));temp.replace(ROOT/"results.json")
def main():
    all_splits={seed:generate(seed) for seed in SEEDS}
    r={"schema":"RL04-TRM-LADDER","params":58754,"config":CFG,"torch":torch.__version__,"threads":torch.get_num_threads(),"source":"c01103738605ba39d1430519b1ee0c62f4c707f8","runs":[],"splits":{seed:{s:{t:hashlib.sha256(x.numpy().tobytes()+y.numpy().tobytes()).hexdigest() for t,(x,y) in v.items()} for s,v in sp.items()} for seed,sp in all_splits.items()}}
    write(r)
    for i,seed in enumerate(SEEDS):
        for recur in ([True,False] if i==0 else [False,True]):
            train(seed,all_splits[seed],recur,r)
    assert len(r["runs"])==12
    for d in r["runs"]:
        m=model(d["seed"]);m.load_state_dict(torch.load(ROOT/d["checkpoint"],map_location="cpu",weights_only=True));d["holdout"]=score(m,all_splits[d["seed"]]["holdout"],d["arm"]=="recurrent")
        d["checkpoint_sha256"]=hashlib.sha256((ROOT/d["checkpoint"]).read_bytes()).hexdigest();write(r)
    r["completed"]=True;write(r);print("COMPLETE",flush=True)
if __name__=="__main__":main()
