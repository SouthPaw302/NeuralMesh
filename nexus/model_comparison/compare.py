"""Read-only comparison of saved I20 LoRA adapters with their exact upstream bases.
No retraining or promotion. Fresh questions are separate from the original test.
"""
import gc,hashlib,json,os,re,sys,time,resource
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
from peft import PeftModel
from huggingface_hub import snapshot_download
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent/'integration_11_20'
OUT=Path(sys.argv[1]); OUT.mkdir(parents=True,exist_ok=True)
ART=Path(sys.argv[2])
SPECS=json.loads((ROOT/'models.json').read_text())
ADAPTER={'smollm2':'499a7148cf4940208c2013cd2da586241e6564b08f01673f5577db75a68ee29d','qwen':'08c58c2701b86215df51ab4059fbfcbf7ea353dbefc30377724bd64d4bd2c91b'}
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def clean(s):return re.sub(r'[.!?]+$','',s.strip()).casefold()
torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
system='Answer briefly and directly. If the information is unavailable, answer unknown.'
data=json.loads((ART/'qwen/dataset.json').read_text());assert (ART/'qwen/dataset.json').read_bytes()==(ART/'smollm2/dataset.json').read_bytes()
assert sha(ART/'qwen/dataset.json')=='686416d0c777af7b11bfdca3fef9e359e93c51ee5bd7d3d6b6e1fcac1cce4bce'
rows=[{**r,'group':k,'split':'original'} for k in ['domain_holdout','general_holdout','unknown_holdout'] for r in data[k]]+[{**r,'split':'fresh'} for r in json.loads((HERE/'fresh.json').read_text())]
train_q={r['q'] for k in ['domain_train','replay_train'] for r in data[k]};assert not train_q.intersection(r['q'] for r in rows)
(OUT/'questions.json').write_text(json.dumps(rows,indent=2))
@torch.inference_mode()
def evaluate(model,tokenizer):
 model.eval();out=[]
 for r in rows:
  x=tokenizer.apply_chat_template([{'role':'system','content':system},{'role':'user','content':r['q']}],tokenize=True,add_generation_prompt=True,return_tensors='pt')
  t=time.perf_counter()
  g=model.generate(x,attention_mask=torch.ones_like(x),max_new_tokens=24,do_sample=False,pad_token_id=tokenizer.eos_token_id)
  answer=tokenizer.decode(g[0,x.shape[1]:],skip_special_tokens=True).strip()
  out.append({**r,'answer':answer,'pass':clean(answer)==clean(r['a']),'seconds':time.perf_counter()-t})
 return out
def summary(rows):
 result={}
 for split in ['original','fresh']:
  rr=[r for r in rows if r['split']==split];result[split]={'correct':sum(r['pass'] for r in rr),'total':len(rr),'seconds':sum(r['seconds'] for r in rr)}
 return result
for name in ['smollm2','qwen']:
 spec=SPECS[name];base_dir=Path(snapshot_download(spec['repo'],revision=spec['revision'],allow_patterns=['config.json','generation_config.json','tokenizer*','vocab.json','merges.txt','special_tokens_map.json','model.safetensors'],max_workers=2))
 assert base_dir.name==spec['revision'] and sha(base_dir/'model.safetensors')==spec['sha256']
 adapter=ART/name/'candidate';assert sha(adapter/'adapter_model.safetensors')==ADAPTER[name]
 prior=json.loads((ART/name/'report.json').read_text());assert prior['candidate']['files']['adapter_config.json']==sha(adapter/'adapter_config.json')
 tokenizer=AutoTokenizer.from_pretrained(base_dir,local_files_only=True,trust_remote_code=False)
 t=time.perf_counter();base=AutoModelForCausalLM.from_pretrained(base_dir,local_files_only=True,trust_remote_code=False,torch_dtype=torch.float32,attn_implementation='sdpa')
 n=sum(p.numel() for p in base.parameters());load=time.perf_counter()-t
 a=evaluate(base,tokenizer);fine=PeftModel.from_pretrained(base,adapter,is_trainable=False,local_files_only=True);b=evaluate(fine,tokenizer)
 report={'name':name,'source':spec,'parameters':n,'adapter_sha256':ADAPTER[name],'load_seconds':load,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'base':{'summary':summary(a),'rows':a},'trained':{'summary':summary(b),'rows':b},'promoted':False,'scope':'fresh inference of exact prior full precision base and LoRA, strict answer match; fresh domain prompts are paraphrases of trained facts / task families'}
 (OUT/(name+'.json')).write_text(json.dumps(report,indent=2));print('NEXUS_COMPARISON',name,json.dumps({'base':summary(a),'trained':summary(b)}),flush=True)
 del fine,base,tokenizer;gc.collect()
