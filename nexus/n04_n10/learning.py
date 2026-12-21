"""Explicit supervised learning runner: incremental multinomial Naive Bayes."""
import math,re,json
from collections import Counter
from pathlib import Path
LABELS=("arithmetic","descriptive","digest","temperature")
def words(s):
    if not isinstance(s,str) or not 0<len(s.strip())<=2000:raise ValueError("invalid description")
    return re.findall(r"[a-z0-9]+",s.lower())
class Router:
    def __init__(self):
        self.examples=[];self.counts={k:Counter() for k in LABELS};self.docs=Counter();self.vocab=set()
    def fit(self,examples):
        if not isinstance(examples,list) or len(examples)>1000:raise ValueError("invalid batch")
        validated=[]
        for row in examples:
            if not isinstance(row,list) or len(row)!=2 or row[1] not in LABELS:raise ValueError("invalid example")
            validated.append((row[0],row[1],words(row[0])))
        if len({(s,k) for s,k,_ in validated}|{tuple(x) for x in self.examples})>10000:raise ValueError("checkpoint capacity exceeded")
        for s,k,w in validated:
            if [s,k] in self.examples:continue
            self.examples.append([s,k]);self.docs[k]+=1;self.counts[k].update(w);self.vocab.update(w)
    def predict(self,description):
        w=words(description);known=[t for t in w if t in self.vocab]
        if not known:return None
        scores={}
        for k in LABELS:
            counts=self.counts[k]
            scores[k]=math.log((self.docs[k]+1)/(sum(self.docs.values())+len(LABELS)))+sum(math.log((counts[t]+1)/(sum(counts.values())+len(self.vocab))) for t in known)
        ranked=sorted(scores,key=lambda k:(-scores[k],k))
        if len(ranked)>1 and abs(scores[ranked[0]]-scores[ranked[1]])<1e-10:return None
        return ranked[0]
    def save(self,path):
        Path(path).write_text(json.dumps({"schema":1,"examples":self.examples},indent=2))
    @classmethod
    def load(cls,path):
        p=Path(path)
        if p.stat().st_size>25_000_000:raise ValueError("checkpoint too large")
        d=json.loads(p.read_text())
        if set(d)!={"schema","examples"} or d["schema"]!=1:raise ValueError("invalid router checkpoint")
        obj=cls()
        for i in range(0,len(d["examples"]),1000):obj.fit(d["examples"][i:i+1000])
        return obj
