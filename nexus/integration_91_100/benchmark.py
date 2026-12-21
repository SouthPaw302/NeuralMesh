"""Re-evaluate restored router checkpoints; re-score saved language outputs.
No remote inference or promotion. Mixed-family weights are explicitly inventoried.
"""
import hashlib,io,json,sys,tempfile,time,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'n11_n20'),str(HERE.parent/'n30_1_n35')]
from engine import NeuralRouter,make_rows,receipt_for,checked,TRAIN,TEST,LABELS
from lab_runtime import caps,schedule
FRESH={
'arithmetic':['tally the signed whole numbers','accumulate the integer transactions','combine the figures into a total','what is the sum of these amounts'],
'descriptive':['characterize this sample by central tendency and dispersion','report the middle measurement and squared deviations','estimate mean median and spread','calculate population statistics for these data'],
'digest':['produce the SHA256 fingerprint of the supplied message','derive a hexadecimal integrity checksum','hash this exact character sequence','generate a digest of these bytes'],
'temperature':['express this centigrade measurement in other scales','translate the Celsius value into Kelvin and Fahrenheit','read a thermometer in alternative units','find Fahrenheit and Kelvin equivalents'],
'dot_product':['sum the products of matching coordinates','calculate the inner product of two sequences','multiply each pair then accumulate the products','scalar product of aligned vectors'],
'threshold':['decide whether the observation reaches the required floor','check if this amount qualifies against a bound','determine whether the minimum has been satisfied','compare measured value to cutoff']
}
def sha(b):return hashlib.sha256(b).hexdigest()
def score(model,rows):
 t=time.perf_counter();pred=[model.predict(r['description']) for r in rows]
 return dict(correct=sum(p==r['kind'] for p,r in zip(pred,rows)),total=len(rows),abstain=pred.count(None),elapsed_ms=round((time.perf_counter()-t)*1000,3),predictions=pred)
def main(root,out):
 root=Path(root);out=Path(out);out.mkdir(exist_ok=False)
 rows=make_rows(FRESH,'i97-audit',300);ret=make_rows(TEST,'i97-retention',400)
 (out/'audit.json').write_text(json.dumps(rows,indent=2))
 candidates={};skipped=[];seen={}
 def evaluate(name,raw):
  h=sha(raw)
  if h in seen:
   seen[h]['aliases'].append(name);return
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'weights.npz';p.write_bytes(raw)
   try:m=NeuralRouter.load(p)
   except Exception as exc:skipped.append({'name':name,'sha256':h,'reason':type(exc).__name__});return
  record={'name':name,'sha256':h,'aliases':[],'fresh':score(m,rows),'retention':score(m,ret),'trained_examples':len(m.trained)}
  seen[h]=record;candidates[name]=record
 for p in sorted((root/'n21_stage').rglob('*.npz')):evaluate(str(p.relative_to(root)),p.read_bytes())
 with zipfile.ZipFile(root/'NEXUS_I31_I40_INCREMENTAL.zip') as z:
  for setname in ['fixture','continued']:
   with zipfile.ZipFile(io.BytesIO(z.read('proof/'+setname+'/research.zip'))) as inner:
    for p in inner.namelist():
     if p.endswith('.npz'):evaluate('I40/'+setname+'/'+p,inner.read(p))
 language={}
 for f in ['nexus-i20-qwen.zip','nexus-i20-smollm2.zip']:
  with zipfile.ZipFile(root/f) as z:
   doc=json.loads(z.read('report.json'));scores={}
   for arm in ['baseline','control','candidate']:
    d=doc[arm].get('eval',doc[arm]);scores[arm]={}
    for domain in ['domain_holdout','general_holdout','unknown_holdout']:
     r=d[domain];n=sum(x['pass'] is True for x in r['rows'])
     assert n==r['correct']
     scores[arm][domain]={'correct':n,'total':len(r['rows'])}
   language[doc['model']]={'parameters':doc['base_parameters'],'source':doc['source'],'scores':scores,'adapter_sha256':sha(z.read('candidate/adapter_model.safetensors')),'evidence':'recount of saved scored generations, no new inference','promoted':False}
 # Actual new local training vs equal-budget replay, using distinct new synthetic development rows.
 base=NeuralRouter.load(root/'n21_stage/n11_n20/results/checkpoint/neural-router.npz')
 training={k:[p+' for a recorded test case' for p in examples[:2]] for k,examples in TRAIN.items()}
 fresh=make_rows(training,'i99-train',50);replay=make_rows(TRAIN,'i99-replay',100)
 assert all(checked(r,receipt_for(r)) for r in fresh)
 reports={}
 for arm,train in [('control',replay+replay[:len(fresh)]),('candidate',replay+fresh)]:
  m=NeuralRouter.load(root/'n21_stage/n11_n20/results/checkpoint/neural-router.npz')
  t=time.perf_counter();m.fit(train,epochs=80);s=time.perf_counter()-t
  m.save(out/(arm+'.npz'));reports[arm]={'rows':len(train),'epochs':80,'train_seconds':s,'fresh':score(m,rows),'retention':score(m,ret),'sha256':sha((out/(arm+'.npz')).read_bytes())}
 reports['baseline']={'fresh':score(base,rows),'retention':score(base,ret)}
 a,b,c=reports['candidate'],reports['baseline'],reports['control']
 eligible=a['fresh']['correct']>max(b['fresh']['correct'],c['fresh']['correct']) and a['retention']['correct']>=max(b['retention']['correct'],c['retention']['correct']) and a['fresh']['abstain']<=b['fresh']['abstain']
 t=time.perf_counter();typed=sum(checked(r,receipt_for(r)) for r in rows);typed_ms=(time.perf_counter()-t)*1000
 resources=caps(root);plan=schedule([{'id':r['id'],'bytes':1024,'units':1,'kind':r['kind'],'model':'typed-v1','priority':'normal'} for r in rows],resources,remote_budget=0)
 report={'scope':'synthetic routing paraphrases, not general language intelligence; not blind external audit','language':language,'routers':candidates,'unsupported':skipped,'new_training':reports,'eligible_for_review':eligible,'promoted':False,'typed_tasks':{'verified':typed,'total':len(rows),'ms':typed_ms},'local_plan':plan,'runner_dispatches':0,'larger_model_comparison':'same dataset Qwen 0.5B vs SmolLM2 135M recorded; no comparable larger-model fresh inference','limitations':['LoRA bases and training stack unavailable locally','unsupported NPZ formats require their original evaluator','no remote credentialed project execution']}
 (out/'report.json').write_text(json.dumps(report,indent=2))
 print(json.dumps({'routers':len(candidates),'unsupported':len(skipped),'language':language,'training':{k:{'fresh':v['fresh']['correct'],'retention':v['retention']['correct']} for k,v in reports.items()},'eligible':eligible,'typed':typed},indent=2))
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
