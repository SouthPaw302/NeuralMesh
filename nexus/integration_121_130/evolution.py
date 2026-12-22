"""Bounded continual training from I120, independent synthetic dev/holdout, no promotion."""
import copy,hashlib,json,sys,time
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent/'integration_111_120'))
from engineering import restore,save,fit,score,probs,matrix,sha,LABELS,make_rows,checked,receipt_for,TRAIN,TEST
# Authored new paraphrases; distinguish the public synthetic benchmark from production traffic.
TRAIN2={
'arithmetic':['calculate inventory balance and extremes','add every recorded signed amount','total the received and spent amounts'],
'descriptive':['central location and population squared spread','report sample center and dispersion measures','compute average midpoint and variance'],
'digest':['fingerprint content using cryptographic hashing','encode a SHA256 hex checksum','derive message authenticity digest of exact bytes'],
'temperature':['change Celsius readings to Fahrenheit and Kelvin','convert a centigrade thermometer reading','find equivalent absolute and Fahrenheit temperatures'],
'dot_product':['multiply aligned vector coordinates and sum','sum products of matching components','evaluate scalar multiplication sum of two vectors'],
'threshold':['test whether reading satisfies minimum criterion','compare numeric observation against required floor','determine whether amount reaches target cutoff']}
DEV={
'arithmetic':['combine signed numbers and find extrema','accumulate monetary entries'],
'descriptive':['find central tendency and squared variation','describe mean midpoint and variance'],
'digest':['produce hash of original text bytes','generate SHA256 content fingerprint'],
'temperature':['express centigrade observation in two scales','convert Celsius to absolute and Fahrenheit reading'],
'dot_product':['calculate summed coordinate products','multiply paired array elements then sum'],
'threshold':['check if measurement passes lower boundary','compare observation to acceptance level']}
HOLD={
'arithmetic':['tally the balance of deposits and withdrawals','total numeric inventory and identify largest and smallest','aggregate recorded whole number entries'],
'descriptive':['calculate arithmetic average middle value and squared spread','summarize center and population variance of observations','give statistical center and dispersion for given readings'],
'digest':['derive SHA256 signature of the exact character string','generate hexadecimal integrity hash of message contents','obtain a cryptographic checksum for these supplied bytes'],
'temperature':['translate the thermal reading from centigrade to Fahrenheit and absolute scales','provide Kelvin and Fahrenheit versions of a Celsius observation','restate measured temperature in alternate thermal units'],
'dot_product':['find the sum after multiplying corresponding tuple elements','compute inner product of paired coordinate arrays','evaluate summed element by element multiplication'],
'threshold':['is the recorded amount sufficient for minimum qualification','judge whether the numerical reading meets its floor','decide if the observation is at least the specified boundary']}
def main(root,out):
 root=Path(root);out=Path(out);out.mkdir(exist_ok=False,parents=True);basepath=root/'i111_proof/continued.npz';base=restore(basepath);anchor=sha(basepath)
 train=make_rows(TRAIN2,'i126-train',600);replay=make_rows(TRAIN,'i126-replay',700);dev=make_rows(DEV,'i126-dev',800);hold=make_rows(HOLD,'i126-holdout',900);ret=make_rows(TEST,'i126-retention',1000)
 sets=[{x['description'].casefold() for x in r} for r in (train,replay,dev,hold,ret)];assert all(not a&b for i,a in enumerate(sets) for b in sets[i+1:])
 assert all(checked(x,receipt_for(x)) for x in train+replay+dev+hold+ret)
 paths={'baseline':basepath};models={'baseline':base};lineage=[];parent='baseline'
 control=fit(copy.deepcopy(base),replay+replay[:len(train)],80);models['replay_control']=control
 for i in range(3):
  name='cycle_'+str(i+1);candidate=fit(copy.deepcopy(models[parent]),replay+train,80);models[name]=candidate
  # Dev only selects next parent; holdout evaluated after freeze.
  accepted=score(candidate,dev)['correct']>=score(models[parent],dev)['correct']
  lineage.append({'candidate':name,'parent':parent,'dev_accepted':accepted})
  if accepted:parent=name
 for n,m in models.items():
  f=out/(n+'.npz');save(m,f);paths[n]=f
  assert np.array_equal(probs(m,matrix(dev)),probs(restore(f),matrix(dev)))
 result={n:{'sha256':sha(paths[n]),'dev':score(m,dev),'holdout':score(m,hold),'retention':score(m,ret)} for n,m in models.items()}
 a=result[parent];b=result['baseline'];c=result['replay_control'];eligible=a['holdout']['correct']>max(b['holdout']['correct'],c['holdout']['correct']) and a['retention']['correct']>=b['retention']['correct']
 assert sha(basepath)==anchor
 report={'scope':'authored synthetic typed specialist routing, not independent external validation','original_sha256':anchor,'parent_selected_by_dev':parent,'lineage':lineage,'variants':result,'eligible_for_review':eligible,'promoted':False,'verified_rows':len(train+replay+dev+hold+ret),'updates':3*80,'control_updates':80,'limitation':'three candidate cycles compared with one replay cycle, not matched total updates; no causal superiority claimed'}
 (out/'evolution-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
