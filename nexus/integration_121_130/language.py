"""One CPU runner. Restore two prior adapters, qualify merges, train 1.5B LoRA."""
import argparse,gc,hashlib,json,os,random,re,resource,sys,time,zipfile,shutil
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
from peft import PeftModel,LoraConfig,get_peft_model
from huggingface_hub import HfApi,snapshot_download
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent
torch.set_num_threads(4);torch.set_num_interop_threads(1)
def read(p):return json.loads(Path(p).read_text())
def write(p,d):Path(p).write_text(json.dumps(d,indent=2))
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def clean(s):return re.sub(r'[.!?]+$','',s.strip()).casefold()
SYSTEM='Answer briefly and directly. If the information is unavailable, answer unknown.'
def prompt(tok,q):return tok.apply_chat_template([{'role':'system','content':SYSTEM},{'role':'user','content':q}],tokenize=True,add_generation_prompt=True,return_tensors='pt')
@torch.inference_mode()
def evaluate(m,tok,rows):
 m.eval();results=[]
 for r in rows:
  x=prompt(tok,r['q']);t=time.perf_counter();g=m.generate(x,attention_mask=torch.ones_like(x),max_new_tokens=24,do_sample=False,pad_token_id=tok.eos_token_id)
  a=tok.decode(g[0,x.shape[1]:],skip_special_tokens=True).strip();results.append({**r,'answer':a,'pass':clean(a)==clean(r['a']),'seconds':time.perf_counter()-t})
 return {'summary':{k:{'correct':sum(x['pass'] for x in results if x['group']==k),'total':sum(x['group']==k for x in results)} for k in sorted({x['group'] for x in results})},'rows':results,'seconds':sum(r['seconds'] for r in results)}
def load(path):
 tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False);m=AutoModelForCausalLM.from_pretrained(path,local_files_only=True,trust_remote_code=False,torch_dtype=torch.float32,attn_implementation='sdpa',low_cpu_mem_usage=True);return m,tok
def download(spec):
 path=Path(snapshot_download(spec['repo'],revision=spec['revision'],allow_patterns=['config.json','generation_config.json','tokenizer*','vocab.json','merges.txt','special_tokens_map.json','model*.safetensors','model.safetensors.index.json'],max_workers=2))
 assert path.name==spec['revision'];weights=spec.get('weights',{'model.safetensors':{'sha256':spec.get('sha256')}})
 for name,v in weights.items():
  assert sha(path/name)==v['sha256']
 return path
def merge_test(out,source):
 # Reconstruct I120 exact algebra from immutable I20 saved adapters.
 sys.path.insert(0,str(ROOT/'integration_111_120'));from engineering import adapters
 old=read(ROOT/'integration_111_120/engineering-report.json')['adapters'];input_dir=out/'merge-input';input_dir.mkdir()
 for n in ['qwen','smollm2']:
  folder=source/n
  name='nexus-i20-'+n+'.zip';expected=old[name]['source_adapter_sha256']
  assert sha(folder/'candidate/adapter_model.safetensors')==expected[0] and sha(folder/'replay-control/adapter_model.safetensors')==expected[1]
  prior=read(folder/'report.json')
  for arm in ['candidate','replay-control']:
   key='candidate' if arm=='candidate' else 'control'
   assert sha(folder/arm/'adapter_config.json')==prior[key]['files']['adapter_config.json']
  with zipfile.ZipFile(input_dir/name,'w') as z:
   for arm in ['candidate','replay-control']:
    for f in ['adapter_config.json','adapter_model.safetensors']:z.write(folder/arm/f,arm+'/'+f)
 modified=out/'reconstructed';modified.mkdir();report=adapters(input_dir,modified)
 for n in ['qwen','smollm2']:
  name='nexus-i20-'+n+'.zip';spec=old[name]['base'];path=download(spec);m,tok=load(path)
  fresh=read(ROOT/'model_comparison/fresh.json');rows=[{**r,'group':'shared12'} for r in fresh]+[{**r,'group':'grounded6'} for r in read(ROOT/'integration_111_120/grounded.json')]
  results={'base':evaluate(m,tok,rows)}
  identities={}
  for arm,folder in [('i20',source/n/'candidate'),('r16',modified/(name.removesuffix('.zip')+'-r16')),('r8',modified/(name.removesuffix('.zip')+'-r8'))]:
   actual=sha(folder/'adapter_model.safetensors');expected=old[name]['outputs'][arm[1:]]['sha256'] if arm!='i20' else old[name]['source_adapter_sha256'][0]
   identities[arm]={'sha256':actual,'i120_or_i20_sha256':expected,'exact_byte_match':actual==expected}
   if arm=='r16':assert actual==expected,'rank16 exact reproduction failed'
   peft=PeftModel.from_pretrained(m,folder,is_trainable=False,local_files_only=True);results[arm]=evaluate(peft,tok,rows);m=peft.unload();del peft;gc.collect()
  d={'source':spec,'identities':identities,'arms':results,'reproduction_note':'rank8 SVD may differ in bytes by BLAS; identity recorded; no claim same weights if digest differs','promoted':False}
  write(out/(n+'-merge.json'),d);print('I130_MERGE',n,json.dumps({'identity':identities,'scores':{k:v['summary'] for k,v in results.items()}}),flush=True)
  del m,tok;gc.collect()
 # Remove redundant originals from output artifact; reconstructed weights and reports retained.
 shutil.rmtree(input_dir)
def train_large(out):
 repo='Qwen/Qwen2.5-1.5B-Instruct';info=HfApi().model_info(repo,files_metadata=True);weights={f.rfilename:{'sha256':f.lfs.sha256,'bytes':f.size} for f in info.siblings if re.fullmatch(r'model.*\.safetensors',f.rfilename) and f.lfs and f.lfs.sha256}
 assert weights and 0<sum(x['bytes'] for x in weights.values())<5_000_000_000
 spec={'repo':repo,'revision':info.sha,'weights':weights};write(out/'large-lock.json',spec);path=download(spec)
 data=read(HERE/'dataset.json');write(out/'large-dataset.json',data)
 m,tok=load(path);nparams=sum(x.numel() for x in m.parameters());assert nparams>1_000_000_000
 baseline=evaluate(m,tok,data['holdout']);write(out/'large-baseline.json',baseline)
 results={'base':baseline};start=time.monotonic()
 for arm,training in [('replay-control',data['control']),('neuralmesh-specialist',data['train'])]:
  torch.manual_seed(130);rng=random.Random(130);rows=training.copy();rng.shuffle(rows)
  model=get_peft_model(m,LoraConfig(r=8,lora_alpha=16,lora_dropout=0.0,target_modules=['q_proj','v_proj'],bias='none',task_type='CAUSAL_LM'))
  params=[v for v in model.parameters() if v.requires_grad];count=sum(v.numel() for v in params);before=[v.detach().clone() for v in params]
  opt=torch.optim.AdamW(params,lr=.001);model.train();losses=[];t=time.monotonic()
  for i,row in enumerate(rows):
   x=prompt(tok,row['q']);full=tok.apply_chat_template([{'role':'system','content':SYSTEM},{'role':'user','content':row['q']},{'role':'assistant','content':row['a']}],tokenize=True,add_generation_prompt=False,return_tensors='pt')
   assert full.shape[1]<=128 and torch.equal(full[:,:x.shape[1]],x)
   label=full.clone();label[:,:x.shape[1]]=-100;opt.zero_grad(set_to_none=True)
   loss=model(input_ids=full,labels=label,use_cache=False).loss;assert torch.isfinite(loss);loss.backward();torch.nn.utils.clip_grad_norm_(params,1.);opt.step();losses.append(float(loss.detach()))
   if (i+1)%3==0:print('I130_TRAIN',arm,i+1,round(losses[-1],4),flush=True)
  assert any(not torch.equal(a,b) for a,b in zip(before,params))
  folder=out/arm;model.save_pretrained(folder,safe_serialization=True)
  # Remove local path metadata, use lock identity and same model for restore.
  cfg=read(folder/'adapter_config.json');cfg['base_model_name_or_path']=repo;cfg['revision']=info.sha;write(folder/'adapter_config.json',cfg)
  elapsed=time.monotonic()-t
  results[arm]={'updates':len(losses),'losses':losses,'trainable_parameters':count,'train_seconds':elapsed,'evaluation':evaluate(model,tok,data['holdout']),'files':{f.name:sha(f) for f in folder.iterdir() if f.is_file()}}
  write(out/(arm+'-report.json'),results[arm]);m=model.unload();del model,opt,params,before;gc.collect()
 # Restore candidate from disk and compare actual generated outputs.
 restored=PeftModel.from_pretrained(m,out/'neuralmesh-specialist',is_trainable=False,local_files_only=True);repeat=evaluate(restored,tok,data['holdout'])
 candidate=results['neuralmesh-specialist']['evaluation'];assert [x['answer'] for x in repeat['rows']]==[x['answer'] for x in candidate['rows']]
 control=results['replay-control']['evaluation'];b=baseline['summary'];c=control['summary'];p=candidate['summary'];eligible=p['domain']['correct']>max(b['domain']['correct'],c['domain']['correct']) and all(p[k]['correct']>=b[k]['correct'] for k in ['general','unknown'])
 summary={'source':spec,'parameters':nparams,'arms':{'base':b,'control':c,'candidate':p},'trainable_parameters':results['neuralmesh-specialist']['trainable_parameters'],'updates_per_arm':18,'restore_exact':True,'eligible_for_review':eligible,'promoted':False,'elapsed_seconds':time.monotonic()-start,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
 write(out/'large-summary.json',summary);print('I130_LARGE',json.dumps(summary),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['merge','train']);p.add_argument('out');p.add_argument('--source');a=p.parse_args();out=Path(a.out);out.mkdir(exist_ok=True,parents=True)
 if a.mode=='merge':merge_test(out,Path(a.source))
 else:train_large(out)
