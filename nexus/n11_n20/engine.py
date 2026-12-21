"""Bounded, local learned embeddings/router and independent deterministic verification."""
import numpy as np
import hashlib,json,math,re,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
# Explicit path to the checkpoint's original N02–N10 modules (or repo siblings).
BASE=ROOT.parent
sys.path[:0]=[str(BASE/'n03'),str(BASE/'n04_n10')]
from protocol import execute,verify
from memory import Memory
from learning import Router
from runtime import execute as worker_execute,fingerprint
LABELS=('arithmetic','descriptive','digest','temperature','dot_product','threshold')
DIM=512;H=32
def features(text):
    if not isinstance(text,str) or not 1<=len(text)<=2000:raise ValueError('bounded description required')
    words=re.findall(r'[a-z]+',text.lower())
    x=np.zeros(DIM,dtype=np.float64)
    for w in words:
        for token in ['w:'+w]+['c:'+('<'+w+'>')[i:i+3] for i in range(len(w))]:
            x[int.from_bytes(hashlib.sha256(token.encode()).digest()[:4],'big')%DIM]+=1
    return x/max(1,np.linalg.norm(x))
class NeuralRouter:
    def __init__(self,seed=410):
        r=np.random.default_rng(seed);self.w=r.normal(0,.09,(DIM,H));self.b=np.zeros(H);self.v=r.normal(0,.09,(H,len(LABELS)));self.c=np.zeros(len(LABELS))
        self.trained=set()
    def hidden(self,x):return np.tanh(x@self.w+self.b)
    def fit(self,rows,epochs=180):
        if not 1<=len(rows)<=1000 or not 1<=epochs<=500:raise ValueError('bounded fit')
        x=np.array([features(r['description']) for r in rows]);y=np.array([LABELS.index(r['kind']) for r in rows]);self.trained.update(r['id'] for r in rows)
        for _ in range(epochs):
            h=self.hidden(x);z=h@self.v+self.c;z-=z.max(axis=1,keepdims=True);p=np.exp(z);p/=p.sum(axis=1,keepdims=True)
            p[np.arange(len(y)),y]-=1;p/=len(y);dh=(p@self.v.T)*(1-h*h)
            self.v-=.35*(h.T@p);self.c-=.35*p.sum(axis=0);self.w-=.35*(x.T@dh);self.b-=.35*dh.sum(axis=0)
    def embedding(self,text):
        h=self.hidden(features(text));return h/max(np.linalg.norm(h),1e-12)
    def predict(self,text):
        x=features(text)
        if not np.any(x):return None
        z=self.hidden(x)@self.v+self.c;z-=z.max();p=np.exp(z);p/=p.sum();idx=int(np.argmax(p))
        return LABELS[idx] if p[idx]>=.55 else None
    def save(self,path):
        np.savez_compressed(path,w=self.w,b=self.b,v=self.v,c=self.c,labels=np.array(LABELS),trained=np.array(sorted(self.trained)))
    @classmethod
    def load(cls,path):
        r=cls()
        with np.load(path,allow_pickle=False) as f:
            if tuple(f['labels'])!=LABELS:raise ValueError('labels mismatch')
            for key,shape in [('w',(DIM,H)),('b',(H,)),('v',(H,len(LABELS))),('c',(len(LABELS),))]:
                a=f[key]
                if a.shape!=shape or not np.isfinite(a).all():raise ValueError('invalid weights')
                setattr(r,key,a.copy())
            r.trained=set(f['trained'].tolist())
        return r

def expected(k,p):
    if k=='arithmetic':
        v=p['values'];s=0
        for a in v:s+=a
        return {'sum':s,'min':sorted(v)[0],'max':sorted(v)[-1],'count':len(v)}
    if k=='descriptive':
        v=sorted(p['values']);n=len(v);m=sum(v)/n;median=(v[(n-1)//2]+v[n//2])/2
        return {'mean':m,'median':median,'population_variance':sum((x-m)**2 for x in v)/n,'count':n}
    if k=='digest':return {'sha256':hashlib.new('sha256',p['text'].encode()).hexdigest()}
    if k=='temperature':
        c=p['celsius'];return {'fahrenheit':32+c*1.8,'kelvin':273.15+c}
    if k=='dot_product':return {'dot':float(sum(a*b for a,b in zip(p['left'],p['right'])))}
    if k=='threshold':return {'passed':p['value']>=p['limit'],'difference':p['value']-p['limit']}
    raise ValueError('unknown expected kind')
def equal(a,b):
    if isinstance(a,dict):return isinstance(b,dict) and a.keys()==b.keys() and all(equal(v,b[k]) for k,v in a.items())
    if type(a)==bool or type(b)==bool:return type(a)==type(b) and a==b
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
    return a==b
def checked(row,receipt):
    task={'id':row['id'],'kind':row['kind'],'payload':row['payload']}
    return (receipt.get('status')=='done' and receipt.get('id')==row['id'] and receipt.get('kind')==row['kind'] and receipt.get('input_sha256')==fingerprint(task) and receipt.get('result_sha256')==fingerprint(receipt.get('result')) and equal(expected(row['kind'],row['payload']),receipt.get('result')))
def receipt_for(row):
    t={'id':row['id'],'kind':row['kind'],'payload':row['payload']}
    r=worker_execute(t)
    if not checked(row,r):raise ValueError('unverified experience')
    return r
TRAIN={
'arithmetic':['add integer values','sum the list','arithmetic total quantities','combine numbers by addition','calculate sum and extrema','total of integers','add the numbers','compute arithmetic total'],
'descriptive':['calculate descriptive statistics','mean median variance','statistics of observations','median and average','population variance of values','summarize distribution','measure average variance','statistics median mean'],
'digest':['compute sha256 hash','hash text string','checksum bytes','digest of message','cryptographic digest','sha256 checksum','hash the document','generate checksum'],
'temperature':['convert Celsius to Fahrenheit','temperature conversion Celsius Kelvin','convert degrees Celsius','fahrenheit and kelvin from Celsius','temperature in degrees','thermal unit conversion','convert celsius temperature','kelvin and fahrenheit'],
'dot_product':['vector dot product','inner product vectors','multiply paired components and sum','dot product two arrays','vector scalar product','compute vector product','paired vector multiplication total','sum elementwise products'],
'threshold':['compare value against threshold','check minimum limit','does value meet threshold','test at least target','compare numeric cutoff','pass if value exceeds limit','threshold check','value versus minimum']
}
TEST={
'arithmetic':['sum these integers','addition of the values','compute total numbers','add quantities together','arithmetic total'],
'descriptive':['median and variance of observations','average values and statistics','mean and population variance','summarize numeric distribution','calculate median statistics'],
'digest':['sha256 of this string','checksum this message','text digest calculation','hash the supplied bytes','cryptographic checksum'],
'temperature':['Celsius degrees into fahrenheit','convert temperature units','what is kelvin from celsius','fahrenheit conversion','celsius thermal conversion'],
'dot_product':['compute inner product of arrays','dot product of paired vectors','scalar product of two vectors','multiply vector components','sum paired products'],
'threshold':['is value at least limit','check against cutoff','meets minimum threshold','test value versus target','compare to numeric limit']
}
def payload(k,i):
    if k in ('arithmetic','descriptive'):return {'values':[i+1,2*i-3,3*i+2,5]}
    if k=='digest':return {'text':f'fixture {i}: integrity evidence'}
    if k=='temperature':return {'celsius':i-7}
    if k=='dot_product':return {'left':[i,2,-1],'right':[3,i,4]}
    return {'value':i-2,'limit':i%4}
def make_rows(table,prefix,offset):
    return [{'id':f'{prefix}-{j}-{i}','description':d,'kind':k,'payload':payload(k,i+offset+j)} for j,(k,descs) in enumerate(table.items()) for i,d in enumerate(descs)]
def route_score(router,rows):
    return sum(router.predict(x['description'])==x['kind'] for x in rows)
def retrieval_score(router,docs,queries):
    vectors=np.array([router.embedding(x['description']) for x in docs])
    return sum(docs[int(np.argmax(vectors@router.embedding(q['description'])))]['kind']==q['kind'] for q in queries)
