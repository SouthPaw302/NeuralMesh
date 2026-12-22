"""Nexus model engineering; immutable originals, dev-only selection, disclosed synthetic tests."""
import hashlib,json,sys,time,zipfile,struct,copy
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'n11_n20'),str(HERE.parent/'n03'),str(HERE.parent/'n02')]
from engine import NeuralRouter,features,LABELS,TRAIN,TEST,make_rows,receipt_for,checked
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def probs(m,x):
 h=np.tanh(x@m.w+m.b);z=h@m.v+m.c;z-=z.max(axis=1,keepdims=True);p=np.exp(z);return p/p.sum(axis=1,keepdims=True)
def matrix(rows):return np.array([features(r['description']) for r in rows])
def score(m,rows):
 t=time.perf_counter();p=probs(m,matrix(rows));y=np.array([LABELS.index(r['kind']) for r in rows]);pred=p.argmax(1);conf=p.max(1);return {'correct':int(((pred==y)&(conf>=.55)).sum()),'top1':int((pred==y).sum()),'total':len(y),'abstain':int((conf<.55).sum()),'elapsed_ms':round((time.perf_counter()-t)*1000,3)}
def fit(m,rows,epochs,teacher=None):
 x=matrix(rows);y=np.eye(len(LABELS))[[LABELS.index(r['kind']) for r in rows]]
 if teacher is not None:y=.65*y+.35*probs(teacher,x)
 for _ in range(epochs):
  h=np.tanh(x@m.w+m.b);z=h@m.v+m.c;z-=z.max(axis=1,keepdims=True);p=np.exp(z);p/=p.sum(1,keepdims=True);p=(p-y)/len(x)
  dh=(p@m.v.T)*(1-h*h);m.v-=.35*(h.T@p);m.c-=.35*p.sum(0);m.w-=.35*(x.T@dh);m.b-=.35*dh.sum(0)
 m.trained.update(r['id'] for r in rows);return m
def widen(m):
 r=copy.deepcopy(m);r.w=np.concatenate([m.w,m.w],1);r.b=np.tile(m.b,2);r.v=np.concatenate([m.v/2,m.v/2],0);return r
def save(m,p):
 np.savez_compressed(p,w=m.w,b=m.b,v=m.v,c=m.c,labels=np.array(LABELS),trained=np.array(sorted(m.trained)))
def restore(p):
 r=NeuralRouter()
 with np.load(p,allow_pickle=False) as d:
  assert tuple(d['labels'])==LABELS
  for k in ['w','b','v','c']:setattr(r,k,d[k].copy())
  r.trained=set(d['trained'].tolist())
 assert r.w.shape==(512,len(r.b)) and r.v.shape==(len(r.b),6) and r.c.shape==(6,) and all(np.isfinite(getattr(r,k)).all() for k in ['w','b','v','c'])
 return r
NEW={
 'arithmetic':['aggregate signed transactions','compute totals and extremes of the inventory','combine debit and credit figures','accumulate quantities into a single balance','tally the input amounts','total the countable items'],
 'descriptive':['describe central tendency and dispersion','report average and middle reading and spread','measure variance and median of a sample','summarize the distribution of readings','compute population statistics for measurements','characterize numeric observations'],
 'digest':['fingerprint the exact supplied string','derive hexadecimal integrity signature','calculate a SHA256 message fingerprint','verify content identity by hashing bytes','obtain a digest from message contents','calculate the checksum of given text'],
 'temperature':['translate centigrade into alternative scales','read a thermometer in Fahrenheit and Kelvin','change Celsius measurement to other units','express thermal reading in Kelvin and Fahrenheit','convert centigrade degrees','restate temperature on alternative scales'],
 'dot_product':['multiply corresponding coordinates and accumulate','compute the scalar product of arrays','sum products of matched entries','evaluate inner product of aligned tuples','multiply vectors pairwise then total','find the sum of componentwise multiplication'],
 'threshold':['decide whether a measurement reaches the floor','verify if observation qualifies for target','judge if the lower bound is satisfied','compare amount with acceptance criterion','determine if cutoff has been reached','report whether value is sufficient']}
DEV={
 'arithmetic':['accumulate the integer entries','add up item quantities'],
 'descriptive':['calculate middle value and dispersion','describe sample mean and variance'],
 'digest':['compute a hexadecimal SHA256 fingerprint','hash the exact given bytes'],
 'temperature':['translate Celsius into Kelvin and Fahrenheit','convert the centigrade reading'],
 'dot_product':['evaluate the inner product of matching arrays','sum the products of vector coordinates'],
 'threshold':['check whether the reading clears its minimum','compare measurement to a required floor']}
FRESH={
 'arithmetic':['what balance results from these signed amounts','count and total these recorded figures','combine the integers and locate their extrema','aggregate numerical transactions'],
 'descriptive':['give the central and squared spread measures','find the center and population dispersion','characterize the numerical distribution','what are the average and midpoint plus variance'],
 'digest':['derive a cryptographic fingerprint for these characters','calculate content identifying hash','produce SHA256 for this exact message','turn the string into an integrity digest'],
 'temperature':['give the absolute and Fahrenheit scale equivalents','translate this centigrade thermometer observation','convert the thermal reading to Kelvin and Fahrenheit','re-express Celsius on two scales'],
 'dot_product':['sum the paired coordinate multiplications','calculate the scalar inner product of two tuples','multiply elements in matching positions then add','evaluate a vector inner product'],
 'threshold':['does the quantity satisfy the specified lower bound','decide whether observation qualifies by numeric minimum','test whether the value reaches the required boundary','compare reading to its cutoff']}
def router(root,out):
 basepath=root/'n21_stage/n11_n20/results/checkpoint/neural-router.npz';base=NeuralRouter.load(basepath);origin=sha(basepath)
 train=make_rows(NEW,'i111-train',100);replay=make_rows(TRAIN,'i111-replay',200);dev=make_rows(DEV,'i111-dev',300);held=make_rows(FRESH,'i111-holdout',400);ret=make_rows(TEST,'i111-retention',500)
 sets=[{r['description'].casefold() for r in x} for x in (train,replay,dev,held,ret)]
 assert all(not a&b for i,a in enumerate(sets) for b in sets[i+1:])
 assert all(checked(r,receipt_for(r)) for r in train+replay+dev+held+ret)
 candidates={'base':base};timings={}
 def train_model(name,m,rows,teacher=None):
  t=time.perf_counter();candidates[name]=fit(m,rows,140,teacher);timings[name]=time.perf_counter()-t
 train_model('equal_replay',copy.deepcopy(base),replay+replay[:len(train)])
 train_model('continued',copy.deepcopy(base),replay+train)
 wide=widen(base);err=float(np.max(np.abs(probs(base,matrix(dev))-probs(wide,matrix(dev)))));assert err<1e-12
 # Break duplicated neuron symmetry only after exact preservation is measured.
 wide.w+=np.random.default_rng(111).normal(0,.002,wide.w.shape)
 train_model('widened',wide,replay+train)
 train_model('distilled',copy.deepcopy(base),replay+train,teacher=candidates['widened'])
 merged=copy.deepcopy(base)
 for k in ['w','b','v','c']:setattr(merged,k,.5*getattr(candidates['continued'],k)+.5*getattr(candidates['distilled'],k))
 merged.trained=candidates['continued'].trained|candidates['distilled'].trained;candidates['merged']=merged
 # Mutation selection uses development only, never the holdout.
 rng=np.random.default_rng(112);mutations=[]
 for i in range(12):
  m=copy.deepcopy(merged)
  for k in ['w','v']:setattr(m,k,getattr(m,k)+rng.normal(0,.01*(1+i//4),getattr(m,k).shape))
  s=score(m,dev);mutations.append((s['correct'],s['top1'],-s['abstain'],i,m))
 best=max(mutations,key=lambda x:x[:4]);candidates['evolved']=best[-1]
 p=copy.deepcopy(merged);threshold=np.quantile(np.abs(p.w),.4);p.w[np.abs(p.w)<=threshold]=0;candidates['pruned']=p
 q=copy.deepcopy(merged);quant={}
 for k in ['w','b','v','c']:
  a=getattr(q,k);scale=max(float(np.max(np.abs(a)))/127,1e-12);v=np.rint(a/scale).clip(-127,127).astype(np.int8);quant[k]=v;quant[k+'_scale']=np.array(scale);setattr(q,k,v.astype(float)*scale)
 candidates['int8_roundtrip']=q;np.savez_compressed(out/'router-int8.npz',**quant,labels=np.array(LABELS))
 report={}
 for name,m in candidates.items():
  p=out/(name+'.npz');save(m,p);r=restore(p);assert np.array_equal(probs(m,matrix(dev)),probs(r,matrix(dev)))
  report[name]={'dev':score(r,dev),'holdout':score(r,held),'retention':score(r,ret),'parameters':sum(getattr(r,k).size for k in ['w','b','v','c']),'file_bytes':p.stat().st_size,'sha256':sha(p),'train_seconds':timings.get(name,0)}
 chosen=max((n for n in candidates if n!='base'),key=lambda n:(report[n]['dev']['correct'],report[n]['dev']['top1'],-report[n]['dev']['abstain']))
 a,b,c=report[chosen],report['base'],report['equal_replay']
 eligible=a['holdout']['correct']>max(b['holdout']['correct'],c['holdout']['correct']) and a['retention']['correct']>=max(b['retention']['correct'],c['retention']['correct'])
 # Ensemble tests same heldout, members fixed before holdout evaluation.
 y=np.array([LABELS.index(r['kind']) for r in held]);px=np.mean([probs(candidates[n],matrix(held)) for n in ['continued','widened','distilled']],axis=0)
 assert sha(basepath)==origin
 return {'scope':'synthetic typed-task router, not language intelligence; authored holdout, not blind external','verified_rows':len(train+replay+dev+held+ret),'train_rows_each':len(train+replay),'baseline_sha256':origin,'widen_exact_max_error':err,'mutation_trials':[{ 'id':x[3],'dev_correct':x[0],'dev_top1':x[1]} for x in mutations],'chosen_by_dev':chosen,'eligible_for_review':eligible,'promoted':False,'variants':report,'int8_bytes':(out/'router-int8.npz').stat().st_size,'pruned_fraction':float(np.mean(candidates['pruned'].w==0)),'ensemble_holdout':{'correct':int(((px.argmax(1)==y)&(px.max(1)>=.55)).sum()),'total':len(y)}}
def safetensors(raw):
 n=struct.unpack('<Q',raw[:8])[0];assert 0<n<1000000 and 8+n<len(raw);h=json.loads(raw[8:8+n]);data=raw[8+n:];out={}
 for k,v in h.items():
  if k=='__metadata__':continue
  a,b=v['data_offsets'];assert v['dtype']=='F32' and 0<=a<b<=len(data) and (b-a)==4*np.prod(v['shape'])
  out[k]=np.frombuffer(data[a:b],dtype='<f4').reshape(v['shape']).copy();assert np.isfinite(out[k]).all()
 return out
def serialize(tensors):
 head={'__metadata__':{'format':'pt'}};parts=[];pos=0
 for name,v in sorted(tensors.items()):
  v=np.asarray(v,dtype='<f4');b=v.tobytes();head[name]={'dtype':'F32','shape':list(v.shape),'data_offsets':[pos,pos+len(b)]};parts.append(b);pos+=len(b)
 raw=json.dumps(head,separators=(',',':')).encode();raw+=b' '*(-len(raw)%8);return struct.pack('<Q',len(raw))+raw+b''.join(parts)
def adapters(root,out):
 report={}
 for f in ['nexus-i20-qwen.zip','nexus-i20-smollm2.zip']:
  path=root/f;origin=sha(path)
  with zipfile.ZipFile(path) as z:
   conf=json.loads(z.read('candidate/adapter_config.json'));other=json.loads(z.read('replay-control/adapter_config.json'));assert conf==other and conf['r']==8 and conf['lora_alpha']==16 and not conf['use_dora'] and not conf['use_rslora']
   raw1=z.read('candidate/adapter_model.safetensors');raw2=z.read('replay-control/adapter_model.safetensors');a=safetensors(raw1);b=safetensors(raw2);assert a.keys()==b.keys()
  spec=json.loads((HERE.parent/'integration_11_20/models.json').read_text())['qwen' if 'qwen' in f else 'smollm2']
  assert conf['base_model_name_or_path'].endswith('/'+spec['revision'])
  merged={};compressed={};errors=[];merge_err=[];rng=np.random.default_rng(113)
  for ka in sorted(a):
   if '.lora_A.' not in ka:continue
   kb=ka.replace('.lora_A.','.lora_B.');A,B,C,D=[x.astype(float) for x in (a[ka],a[kb],b[ka],b[kb])]
   assert A.shape==C.shape and B.shape==D.shape
   # Equal-weight blend of rank-8 deltas with scale 2. Rank-16 scale 1.
   X=np.concatenate([A,C],axis=0);Y=np.concatenate([B,D],axis=1)
   merged[ka]=X;merged[kb]=Y
   # SVD of small core via QR, no huge dense weight matrices.
   u,r=np.linalg.qr(Y);v,s=np.linalg.qr(X.T);l,sv,rt=np.linalg.svd(r@s.T,full_matrices=False)
   rank=8;aa=(np.sqrt(sv[:rank])[:,None]*rt[:rank])@v.T;bb=(u@l[:,:rank])*np.sqrt(sv[:rank])[None,:]
   compressed[ka]=aa;compressed[kb]=bb
   probe=rng.normal(size=(A.shape[1],4));target=B@(A@probe)+D@(C@probe);den=max(np.linalg.norm(target),1e-12)
   merge_err.append(float(np.linalg.norm(Y@(X@probe)-target)/den));errors.append(float(np.linalg.norm(bb@(aa@probe)-target)/den))
  assert max(merge_err)<1e-10
  results={}
  for rank,tensors in [(16,merged),(8,compressed)]:
   folder=out/(f.removesuffix('.zip')+'-r'+str(rank));folder.mkdir()
   c={**conf,'r':rank,'lora_alpha':rank,'base_model_name_or_path':spec['repo'],'revision':spec['revision']}
   p=folder/'adapter_model.safetensors';p.write_bytes(serialize(tensors));(folder/'adapter_config.json').write_text(json.dumps(c,indent=2))
   reread=safetensors(p.read_bytes());assert all(np.allclose(reread[k],v,rtol=1e-6,atol=1e-8) for k,v in tensors.items())
   results[str(rank)]={'sha256':sha(p),'bytes':p.stat().st_size}
  assert sha(path)==origin
  report[f]={'base':spec,'source_zip_sha256':origin,'source_adapter_sha256':[hashlib.sha256(x).hexdigest() for x in [raw1,raw2]],'modules':len(merge_err),'exact_blend_max_probe_relative_error':max(merge_err),'rank8_mean_probe_relative_error':float(np.mean(errors)),'rank8_max_probe_relative_error':max(errors),'outputs':results,'language_inference_verified':False,'promoted':False}
 return report
if __name__=='__main__':
 root=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(exist_ok=False,parents=True);r={'router':router(root,out),'adapters':adapters(root,out)}
 (out/'engineering-report.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
