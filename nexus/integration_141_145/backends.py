"""Registered native sandbox backends. Local calibration is a training lifecycle proof,
not an intelligence comparison. Language adapter training runs only with pinned offline assets."""
import json,hashlib,math
from pathlib import Path
import numpy as np
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def calibration(source,out,spec):
    data=json.loads(source.read_bytes())
    if set(data)!={'train','holdout'}:raise ValueError('dataset fields')
    def matrix(rows):
        a=np.asarray(rows,dtype=float)
        if a.ndim!=2 or a.shape[1]!=2 or not 4<=len(a)<=256 or not np.isfinite(a).all() or np.max(np.abs(a))>100:raise ValueError('calibration rows')
        return np.column_stack([a[:,0],np.ones(len(a))]),a[:,1]
    x,y=matrix(data['train']);h,z=matrix(data['holdout'])
    if set(x[:,0])&set(h[:,0]):raise ValueError('holdout overlap')
    w=np.zeros(2);before=float(np.mean((h@w-z)**2))
    lr=.5/(np.linalg.norm(x,2)**2/len(x))
    for _ in range(400):w-=lr*(x.T@(x@w-y)/len(x))
    np.savez(out/'model.npz',weights=w)
    with np.load(out/'model.npz',allow_pickle=False) as d:restored=d['weights']
    assert np.array_equal(w,restored)
    after=float(np.mean((h@restored-z)**2))
    return {'mode':'numeric calibration training; new lifecycle proof only','updates':400,'before_mse':before,'after_mse':after,'restored_exact':True,'promoted':False}
def language_adapter(base_dir,parent_dir,base_lock,parent_lock):
    """Use offline, operator-provided safetensors. Return a registered trusted backend."""
    base_dir=Path(base_dir);parent_dir=Path(parent_dir)
    def check_assets():
        for folder,lock in ((base_dir,base_lock),(parent_dir,parent_lock)):
            for name,digest in lock.items():
                if Path(name).name!=name or sha(folder/name)!=digest:raise ValueError('model asset mismatch')
    def run(source,out,spec):
        check_assets()
        import torch
        from transformers import AutoModelForCausalLM,AutoTokenizer
        from peft import PeftModel
        torch.set_num_threads(4);torch.manual_seed(141)
        data=json.loads(source.read_bytes())
        if set(data)!={'train','holdout'} or not 1<=len(data['train'])<=8 or not 1<=len(data['holdout'])<=8:raise ValueError('bounded language data')
        for r in data['train']+data['holdout']:
            if set(r)!={'q','a'} or not all(isinstance(v,str) and 0<len(v)<=300 for v in r.values()):raise ValueError('language row')
        if {r['q'] for r in data['train']}&{r['q'] for r in data['holdout']}:raise ValueError('holdout overlap')
        tok=AutoTokenizer.from_pretrained(base_dir,local_files_only=True,trust_remote_code=False)
        m=AutoModelForCausalLM.from_pretrained(base_dir,local_files_only=True,trust_remote_code=False,torch_dtype=torch.float32,attn_implementation='sdpa',low_cpu_mem_usage=True)
        model=PeftModel.from_pretrained(m,parent_dir,is_trainable=True,local_files_only=True)
        params=[p for p in model.parameters() if p.requires_grad];before=[p.detach().clone() for p in params]
        opt=torch.optim.AdamW(params,lr=.0001);losses=[]
        def prompt(q):return tok.apply_chat_template([{'role':'user','content':q}],tokenize=True,add_generation_prompt=True,return_tensors='pt')
        model.train()
        for r in data['train']:
            x=prompt(r['q']);full=tok.apply_chat_template([{'role':'user','content':r['q']},{'role':'assistant','content':r['a']}],tokenize=True,add_generation_prompt=False,return_tensors='pt')
            assert full.shape[1]<=192 and torch.equal(full[:,:x.shape[1]],x)
            labels=full.clone();labels[:,:x.shape[1]]=-100;opt.zero_grad(set_to_none=True)
            loss=model(input_ids=full,labels=labels,use_cache=False).loss;assert torch.isfinite(loss)
            loss.backward();torch.nn.utils.clip_grad_norm_(params,1.);opt.step();losses.append(float(loss.detach()))
        if not any(not torch.equal(a,b) for a,b in zip(before,params)):raise ValueError('no weight update')
        model.save_pretrained(out/'adapter',safe_serialization=True)
        def evaluate(q,active):
            active.eval();x=prompt(q)
            with torch.inference_mode():y=active.generate(x,attention_mask=torch.ones_like(x),max_new_tokens=16,do_sample=False,pad_token_id=tok.eos_token_id)
            return tok.decode(y[0,x.shape[1]:],skip_special_tokens=True)
        results=[evaluate(r['q'],model) for r in data['holdout']]
        m=model.unload();del model,opt,before,params
        restored=PeftModel.from_pretrained(m,out/'adapter',is_trainable=False,local_files_only=True)
        assert [evaluate(r['q'],restored) for r in data['holdout']]==results
        check_assets()
        return {'mode':'native Nexus offline PEFT update and restoration, not efficacy benchmark','updates':len(losses),'losses':losses,'restored_exact':True,'outputs':results,'promoted':False}
    return run
