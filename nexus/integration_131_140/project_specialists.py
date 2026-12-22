"""Read-only, narrow project capability specialists; no external execution."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
CAPS={
 'LibertyDJ':('78061861e9b933eb93597c19c0cf255aded05d20',[
 'Browser DJ workspace for learning music performance','native desktop audio routing and production','WebRTC actual session traffic','manual SDP pairing diagnostics','embedded music analysis under the interface'],[
 'Pair a browser performance session with a short PIN','Practice live mixing in the browser','Use native audio routing for deck output','Pair peers manually when rendezvous is absent']),
 'GodRender':('2b44bb24b0ec8dae1acc03c4a26fb20cce228f80',[
 'Godot 2D and 3D scene rendering','browser film production storyboard shots and assembly','canonical FX registry with provenance','moving proof and human Director acceptance','FFmpeg video tooling and depth camera experiments'],[
 'Review a camera motion proof for a film shot','Assemble cuts using canonical transitions','Check an imported workprint before final review','Preserve source hashes for a visual effect technique']),
 'EarthObservatory':('f446f789847daefbaf80e8b503847cff6801dac3',[
 'Planetary climate observations and forecast comparison','HadCRUT archive backup and restore','global station temperature observations','scientific source data lineage and numerical contracts','historical climate and ocean data reproducibility'],[
 'Validate the archive replay for a weather observation','Distinguish projection from an operational forecast','Compare historical station temperature records','Preserve ocean and paleoclimate source provenance'])
}
def run(out):
 train=[(q,k) for k,(_,qs,_) in CAPS.items() for q in qs]; test=[(q,k) for k,(_,_,qs) in CAPS.items() for q in qs]
 vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(2,5));x=vec.fit_transform([q for q,k in train]); y=[k for q,k in train]
 models={k:LogisticRegression(C=8,max_iter=500,random_state=140).fit(x,[int(v==k) for v in y]) for k in CAPS}
 p=np.stack([m.predict_proba(vec.transform([q for q,k in test]))[:,1] for m in models.values()],axis=1)
 results=[dict(question=q,expected=k,predicted=list(models)[i],correct=k==list(models)[i]) for (q,k),i in zip(test,p.argmax(1))]
 out.mkdir(exist_ok=True,parents=True)
 weights=out/'project-specialists.npz'
 np.savez_compressed(weights,coef=np.stack([m.coef_[0] for m in models.values()]),intercept=np.array([m.intercept_[0] for m in models.values()]),projects=np.array(list(models)),vocabulary=np.array(sorted(vec.vocabulary_,key=vec.vocabulary_.get)),idf=vec.idf_)
 with np.load(weights,allow_pickle=False) as a:assert a['coef'].shape[0]==3
 report=dict(sources={k:{'repo':'SouthPaw302/'+k,'path':'README.md','blob_sha':v[0]} for k,v in CAPS.items()},training_count=len(train),holdout_count=len(test),correct=sum(r['correct'] for r in results),rows=results,weight_sha256=hashlib.sha256(weights.read_bytes()).hexdigest(),scope='three trained binary project capability specialists; authored scenario routing only; no credentialed project execution or production eligibility')
 (out/'project-specialists.json').write_text(json.dumps(report,indent=2)); print(report['correct'],len(test))
if __name__=='__main__':run(Path(sys.argv[1]))
