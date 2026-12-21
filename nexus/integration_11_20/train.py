"""CPU LoRA experiment on the upstream trainable checkpoints, not quantized ONNX."""
import argparse, hashlib, json, math, os, random, re, resource, time, gc
from pathlib import Path
from dataset import rows
ROOT=Path(__file__).resolve().parent
def digest(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False).encode()
def score(expected,actual):
    def clean(x):return re.sub(r'[.!?]+$','',x.strip()).casefold()
    return clean(expected)==clean(actual)
def main():
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['smollm2','qwen'],required=True);p.add_argument('--out',required=True);q=p.parse_args()
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import LoraConfig, get_peft_model, PeftModel
    torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
    torch.manual_seed(426);random.seed(426)
    target=Path(q.out);target.mkdir(parents=True,exist_ok=False)
    spec=json.loads((ROOT/'models.json').read_text())[q.model]
    data=rows();(target/'dataset.json').write_bytes(canon(data))
    start=time.perf_counter()
    base_dir=Path(snapshot_download(spec['repo'],revision=spec['revision'],allow_patterns=['config.json','generation_config.json','tokenizer*','vocab.json','merges.txt','special_tokens_map.json','model.safetensors','README.md','LICENSE*'],max_workers=2))
    assert base_dir.name==spec['revision']
    assert digest(base_dir/'model.safetensors')==spec['sha256'],'upstream weight mismatch'
    tokenizer=AutoTokenizer.from_pretrained(base_dir,local_files_only=True,trust_remote_code=False)
    def load():
        return AutoModelForCausalLM.from_pretrained(base_dir,local_files_only=True,trust_remote_code=False,torch_dtype=torch.float32,attn_implementation='sdpa')
    base=load();base.eval()
    nparams=sum(v.numel() for v in base.parameters())
    system='Answer briefly and directly. If the information is unavailable, answer unknown.'
    def messages(question):return [{'role':'system','content':system},{'role':'user','content':question}]
    def prompt(question):
        return tokenizer.apply_chat_template(messages(question),tokenize=True,add_generation_prompt=True,return_tensors='pt')
    def example(row):
        x=prompt(row['q']);full=tokenizer.apply_chat_template(messages(row['q'])+[{'role':'assistant','content':row['a']}],tokenize=True,add_generation_prompt=False,return_tensors='pt')
        # Both supported chat templates share the prompt prefix.
        assert full.shape[1]>x.shape[1] and torch.equal(full[:,:x.shape[1]],x),'template prefix mismatch'
        assert full.shape[1]<=160,'training sequence bound'
        labels=full.clone();labels[:,:x.shape[1]]=-100
        return full,labels
    @torch.inference_mode()
    def evaluate(model,*,conversation=True):
        model.eval();result={}
        for k in ['domain_holdout','general_holdout','unknown_holdout']:
            rr=[]
            for r in data[k]:
                x=prompt(r['q']);t=time.perf_counter()
                g=model.generate(x,attention_mask=torch.ones_like(x),max_new_tokens=24,do_sample=False,pad_token_id=tokenizer.eos_token_id)
                a=tokenizer.decode(g[0,x.shape[1]:],skip_special_tokens=True).strip()
                full,y=example(r);nll=float(model(input_ids=full,labels=y,use_cache=False).loss)
                rr.append({'id':r['id'],'answer':a,'expected':r['a'],'pass':score(r['a'],a),'loss':nll,'seconds':time.perf_counter()-t})
            result[k]={'correct':sum(r['pass'] for r in rr),'total':len(rr),'mean_loss':sum(r['loss'] for r in rr)/len(rr),'rows':rr}
        if conversation:
            rr=[]
            for question in data['conversation']:
                x=prompt(question);t=time.perf_counter()
                g=model.generate(x,attention_mask=torch.ones_like(x),max_new_tokens=48,do_sample=False,pad_token_id=tokenizer.eos_token_id)
                rr.append({'question':question,'answer':tokenizer.decode(g[0,x.shape[1]:],skip_special_tokens=True).strip(),'seconds':time.perf_counter()-t})
            result['conversation']=rr
        return result
    baseline=evaluate(base)
    print('NEXUS_BASELINE',json.dumps({k:v['correct'] for k,v in baseline.items() if isinstance(v,dict)}),flush=True)
    # Both arms have exactly 26 optimizer updates, same rank/seed/LR.
    replay=data['replay_train'];domain=data['domain_train']
    control_rows=(replay*2)[:26];candidate_rows=domain+replay
    def train(model,training,arm):
        torch.manual_seed(426);r=random.Random(426)
        training=list(training);r.shuffle(training)
        model=get_peft_model(model,LoraConfig(r=8,lora_alpha=16,lora_dropout=0.0,target_modules=['q_proj','v_proj'],bias='none',task_type='CAUSAL_LM'))
        params=[v for v in model.parameters() if v.requires_grad]
        count=sum(v.numel() for v in params);assert 0<count<nparams
        prior=[v.detach().clone() for v in params]
        optimizer=torch.optim.AdamW(params,lr=0.001)
        losses=[];model.train();t=time.perf_counter()
        for i,row in enumerate(training):
            x,y=example(row);optimizer.zero_grad(set_to_none=True)
            loss=model(input_ids=x,labels=y,use_cache=False).loss
            assert torch.isfinite(loss);loss.backward()
            torch.nn.utils.clip_grad_norm_(params,1.0)
            optimizer.step();losses.append(float(loss.detach()))
            if (i+1)%5==0:print('NEXUS_TRAIN',q.model,arm,i+1,round(losses[-1],4),flush=True)
        elapsed=time.perf_counter()-t
        assert any(not torch.equal(a,b) for a,b in zip(prior,params)),'no weight changes'
        path=target/arm;model.save_pretrained(path,safe_serialization=True)
        # PEFT is unloaded without merge; production base never changes.
        evaluation=evaluate(model,conversation=arm=='candidate')
        evidence={'updates':len(training),'trainable_parameters':count,'losses':losses,'train_seconds':elapsed,'eval':evaluation,'files':{f.name:digest(f) for f in path.iterdir() if f.is_file()}}
        base=model.unload();del model,optimizer,params,prior;gc.collect()
        return base,evidence
    base,control=train(base,control_rows,'replay-control')
    # Reload pristine base rather than continuing control state.
    del base;gc.collect();base=load()
    base,candidate=train(base,candidate_rows,'candidate')
    del base;gc.collect();base=load()
    restored=PeftModel.from_pretrained(base,target/'candidate',is_trainable=False,local_files_only=True)
    restored.eval();repeat=evaluate(restored)
    def identities(ev):return {k:[(r['id'],r['answer'],r['pass']) for r in v['rows']] for k,v in ev.items() if isinstance(v,dict)}
    assert identities(repeat)==identities(candidate['eval']),'restored candidate differs'
    assert [r['answer'] for r in repeat['conversation']]==[r['answer'] for r in candidate['eval']['conversation']]
    # No automatic promotion; only entry for additional review if measured gate passes.
    get=lambda ev,k:ev[k]['correct']
    eligible=(get(repeat,'domain_holdout')>max(get(baseline,'domain_holdout'),get(control['eval'],'domain_holdout')) and get(repeat,'general_holdout')>=get(baseline,'general_holdout') and get(repeat,'unknown_holdout')>=get(baseline,'unknown_holdout'))
    report={'model':q.model,'source':spec,'dataset_sha256':hashlib.sha256(canon(data)).hexdigest(),'base_parameters':nparams,'baseline':baseline,'control':control,'candidate':candidate,'restore_exact_match':True,'eligible_for_review':eligible,'promoted':False,'wall_seconds':time.perf_counter()-start,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'torch':torch.__version__,'protocol':'12 held-out domain paraphrases of trained facts, 6 general tasks, 2 unknowns; 3 qualitative samples; same budget replay control; no independent human rating'}
    (target/'report.json').write_bytes(canon(report))
    summary={k:{'base':get(baseline,k),'replay':get(control['eval'],k),'candidate':get(repeat,k),'total':repeat[k]['total']} for k in ['domain_holdout','general_holdout','unknown_holdout']}
    print('NEXUS_RESULT '+json.dumps({'model':q.model,'summary':summary,'trainable_parameters':candidate['trainable_parameters'],'updates':candidate['updates'],'loss_first':candidate['losses'][0],'loss_last':candidate['losses'][-1],'restore_exact_match':True,'eligible_for_review':eligible,'promoted':False,'seconds':report['wall_seconds'],'peak_rss_kib':report['peak_rss_kib'],'files':candidate['files'],'conversation':candidate['eval']['conversation']},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
