"""I134/I136–139: narrow source-backed specialist prediction and matched controls.
No language model or production claims. All train/calibration/evaluation isolated."""
import json,sys,hashlib,time
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.neural_network import MLPClassifier

def run(data,out):
 t=time.monotonic()
 rows=data['rows']; split=lambda s:[r for r in rows if r['split']==s]
 tr,dv,ho=map(split,['train','dev','holdout'])
 classes=np.array(sorted({r['fact'] for r in tr})); y=np.array([r['fact'] for r in tr]); answers={r['fact']:r['a'] for r in tr}
 fit_text=lambda rr:[r['q'] for r in rr]
 vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(2,5),sublinear_tf=True)
 x=vec.fit_transform(fit_text(tr)); d=vec.transform(fit_text(dv)); h=vec.transform(fit_text(ho))
 def norm(z):
  z=np.maximum(z,1e-9);return z/z.sum(1,keepdims=True)
 def retrieve(a):
  s=cosine_similarity(a,x)
  scores=np.stack([s[:,y==c].max(1) for c in classes],axis=1)
  return norm(np.exp(scores*8))
 lr=LogisticRegression(max_iter=500,C=8,random_state=140).fit(x,y)
 nb=MultinomialNB(alpha=.1).fit(x,y)
 base={'retrieval':retrieve,'logistic':lr.predict_proba,'bayes':nb.predict_proba}
 def ensemble(a):return sum(f(a) for f in base.values())/len(base)
 def score(p,rr):
  pred=classes[p.argmax(1)]
  return {'fact_correct':sum(int(a==r['fact']) for a,r in zip(pred,rr)), 'answer_correct':sum(int(answers[int(a)]==r['a']) for a,r in zip(pred,rr)), 'total':len(rr),'rows':[{'id':r['id'],'predicted_fact':int(a),'answer':answers[int(a)],'expected':r['a'],'confidence':float(b.max())} for a,b,r in zip(pred,p,rr)]}
 dev={k:score(f(d),dv) for k,f in base.items()}
 best=max(base,key=lambda k:(dev[k]['fact_correct'],dev[k]['answer_correct'],k))
 # Distillation: teacher soft targets from retrieval + models only on train.
 # Matched student updates, same initialization, identical feature and data budget.
 X=x.toarray(); Y=np.eye(len(classes))[y]; teacher=ensemble(x)
 rng=np.random.default_rng(140); initial=rng.normal(0,.01,(X.shape[1],len(classes)))
 def fit(target,steps,w=None):
  w=initial.copy() if w is None else w.copy()
  for _ in range(steps):
   logits=X@w; logits-=logits.max(1,keepdims=True); p=norm(np.exp(logits))
   w-=.8*(X.T@(p-target)/len(X)+.001*w)
  return w
 def predict(w,a):z=a@w;z-=z.max(1,keepdims=True);return norm(np.exp(z))
 hard=fit(Y,240); soft=fit(.65*Y+.35*teacher,240)
 # Dev-only selection of a bounded evolution candidate using the same 240 updates in each arm.
 stages=[fit(.65*Y+.35*teacher,80)]
 stages.append(fit(.65*Y+.35*teacher,80,stages[-1]))
 stages.append(fit(.65*Y+.35*teacher,80,stages[-1]))
 devstage=[score(predict(w,d),dv) for w in stages]
 chosen=max(range(3),key=lambda i:(devstage[i]['fact_correct'],-i))
 # Fixed compute-budget control: three independent same-architecture members with different regularization.
 controls=[LogisticRegression(max_iter=500,C=c,random_state=140).fit(x,y) for c in (2,8,16)]
 def homogeneous(a):return sum(f.predict_proba(a) for f in controls)/3
 methods={**base,'heterogeneous_3':ensemble,'homogeneous_3':homogeneous,'hard_student':lambda a:predict(hard,a),'distilled_student':lambda a:predict(soft,a),'dev_selected_evolution':lambda a:predict(stages[chosen],a)}
 results={k:{'dev':score(f(d),dv),'holdout':score(f(h),ho)} for k,f in methods.items()}
 out.mkdir(exist_ok=True,parents=True)
 for name,w in [('hard',hard),('distilled',soft),('evolved',stages[chosen])]:
  p=out/(name+'.npz')
  np.savez_compressed(p,weights=w,classes=classes,vocabulary=np.array(sorted(vec.vocabulary_,key=vec.vocabulary_.get)),idf=vec.idf_)
  with np.load(p,allow_pickle=False) as z:assert np.array_equal(z['weights'],w)
 report=dict(scope='narrow source-grounded authored scenario classification, no blind external evaluation or LLM superiority claim',split_counts={s:len(split(s)) for s in ('train','dev','holdout')},best_individual_selected_on_dev=best,results=results,chosen_evolution_cycle=chosen+1,dev_evolution=devstage,teacher='three local learners, trained on train only; soft in-sample teacher supervision',matched_students_updates=240,collective_control='three heterogeneous predictions versus three homogeneous predictions and dev-best individual; not matched FLOPs',weights={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob('*.npz')},promoted=False,elapsed_seconds=time.monotonic()-t)
 (out/'local-report.json').write_text(json.dumps(report,indent=2))
 print(json.dumps({k:v['holdout']['fact_correct'] for k,v in results.items()}))
if __name__=='__main__':run(json.loads(Path(sys.argv[1]).read_text()),Path(sys.argv[2]))
