"""I132: continue exact I130 PEFT adapter, matched replay control, new scenarios and retention."""
import gc,hashlib,json,random,resource,sys,time
from pathlib import Path
import torch
from peft import PeftModel
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integration_121_130'))
from language import download,load,evaluate,prompt,SYSTEM,sha,read,write
LOCK={'repo':'Qwen/Qwen2.5-1.5B-Instruct','revision':'989aa7980e4cf806f80c7fef2b1adb7bc71aa306','weights':{'model.safetensors':{'sha256':'dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee','bytes':3087467144}}}
FILES={'adapter_config.json':'b0501c31e207de080e53e124b6a759cee54fad7cef309068d2837c6f9ba0626e','adapter_model.safetensors':'b99684dc34947452b9e315b58ada79c877eafbb33a3b51927651455e46139c6a'}
def main(source,out):
 out.mkdir(exist_ok=True,parents=True)
 parent=source/'large/neuralmesh-specialist'
 assert all(sha(parent/k)==v for k,v in FILES.items())
 assert read(source/'large/large-lock.json')==LOCK
 data=read(HERE/'dataset.json')['rows'];old=read(HERE.parent/'integration_121_130/dataset.json')
 def format(r):return {**r,'q':r['q']+' Reply with only the answer.'}
 domain=[format(r) for r in data if r['split']=='train' and r['group']=='cpu']
 fresh=[format(r) for r in data if r['split']=='holdout' and r['group']=='cpu']
 dev=[format(r) for r in data if r['split']=='dev' and r['group']=='cpu']
 retention=[{**r,'group':'retention-'+r['group']} for r in old['holdout']]
 # 36 new scenario examples and 12 replay items, equal optimizer steps control.
 replay=old['train'];candidate=domain+[replay[i%len(replay)] for i in range(12)]
 control=[replay[i%len(replay)] for i in range(len(candidate))]
 model,tok=load(download(LOCK));base=model
 def measure(m):return {'fresh':evaluate(m,tok,fresh),'retention':evaluate(m,tok,retention),'dev':evaluate(m,tok,dev)}
 current=PeftModel.from_pretrained(base,parent,is_trainable=False,local_files_only=True)
 results={'parent':measure(current)};base=current.unload();del current;gc.collect()
 write(out/'parent.json',results['parent'])
 for arm,rows in [('control',control),('continued',candidate)]:
  torch.manual_seed(140);r=random.Random(140);rows=rows.copy();r.shuffle(rows)
  m=PeftModel.from_pretrained(base,parent,is_trainable=True,local_files_only=True)
  params=[p for p in m.parameters() if p.requires_grad];before=[v.detach().clone() for v in params];opt=torch.optim.AdamW(params,lr=.0005);m.train();losses=[];start=time.monotonic()
  for i,row in enumerate(rows):
   x=prompt(tok,row['q']);full=tok.apply_chat_template([{'role':'system','content':SYSTEM},{'role':'user','content':row['q']},{'role':'assistant','content':row['a']}],tokenize=True,return_tensors='pt')
   assert full.shape[1]<=192 and torch.equal(full[:,:x.shape[1]],x)
   labels=full.clone();labels[:,:x.shape[1]]=-100;opt.zero_grad(set_to_none=True)
   loss=m(input_ids=full,labels=labels,use_cache=False).loss;assert torch.isfinite(loss);loss.backward();torch.nn.utils.clip_grad_norm_(params,1.);opt.step();losses.append(float(loss.detach()))
  assert any(not torch.equal(a,b) for a,b in zip(before,params))
  folder=out/arm;m.save_pretrained(folder,safe_serialization=True);cfg=read(folder/'adapter_config.json');cfg['base_model_name_or_path']=LOCK['repo'];cfg['revision']=LOCK['revision'];write(folder/'adapter_config.json',cfg)
  results[arm]={'updates':len(losses),'losses':losses,'train_seconds':time.monotonic()-start,'evaluation':measure(m),'files':{f.name:sha(f) for f in folder.iterdir() if f.is_file()}}
  write(out/(arm+'.json'),results[arm]);base=m.unload();del m,opt,params,before;gc.collect()
 restored=PeftModel.from_pretrained(base,out/'continued',is_trainable=False,local_files_only=True)
 repeat=evaluate(restored,tok,fresh);assert [r['answer'] for r in repeat['rows']]==[r['answer'] for r in results['continued']['evaluation']['fresh']['rows']]
 def scores(r):return {k:{'correct':sum(x['pass'] for x in v['rows']),'total':len(v['rows'])} for k,v in r.items()}
 summary={'source':LOCK,'parent_adapter':FILES,'parent':scores(results['parent']),'control':scores(results['control']['evaluation']),'continued':scores(results['continued']['evaluation']),'updates_per_arm':len(candidate),'restored_exact':True,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'promoted':False,'scope':'new authored CPU contract scenarios, prior retention, not blind external evaluation'}
 write(out/'summary.json',summary);print('I140_CONTINUATION',json.dumps(summary),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
