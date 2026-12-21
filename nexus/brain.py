"""Bounded, offline brain experiment. No network, credentials, shell tools or background service."""
import argparse, hashlib, json, multiprocessing as mp, os, sqlite3, time
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent
DB=ROOT/'memory.sqlite'
WEIGHTS=ROOT/'weights.npz'
ROLES=['archive','research','review','math','writing','index','test','planning']
STATES=['ready','waiting','complete','blocked']
ACTIONS=['check','record','report','verify']
TOPICS=['source','result','note','task','claim','draft']
VOCAB=['<pad>','<end>']+sorted(set(['worker','status','action','on','then','log','is','the']+ROLES+STATES+ACTIONS+TOPICS))
IDS={s:i for i,s in enumerate(VOCAB)}
C=4; E=16; H=48

def rows():
    train=[]; test=[]
    for i,r in enumerate(ROLES):
      for j,s in enumerate(STATES):
       for k,a in enumerate(ACTIONS):
        for l,t in enumerate(TOPICS):
         words=f'worker {r} status {s} action {a} on {t} then log the result <end>'.split()
         (test if (i+j+k+l)%7==0 else train).append(words)
    return train,test

def examples(seqs):
    x=[]; y=[]
    for words in seqs:
      ctx=[0]*C
      for w in words:
        x.append(ctx.copy()); y.append(IDS[w]); ctx=ctx[1:]+[IDS[w]]
    return np.array(x),np.array(y)

def forward(p,x):
    e=p['emb'][x].reshape(len(x),-1); h=np.tanh(e@p['w1']+p['b1']); z=h@p['w2']+p['b2']; z-=z.max(axis=1,keepdims=True)
    q=np.exp(z); q/=q.sum(axis=1,keepdims=True)
    return e,h,q

def metrics(p,x,y):
    q=forward(p,x)[2]; return {'loss':float(-np.log(q[np.arange(len(y)),y]+1e-12).mean()),'accuracy':float((q.argmax(1)==y).mean())}

def train():
    rng=np.random.default_rng(37); v=len(VOCAB)
    p={'emb':rng.normal(0,.12,(v,E)).astype('f'),'w1':rng.normal(0,.12,(C*E,H)).astype('f'),'b1':np.zeros(H,'f'),'w2':rng.normal(0,.12,(H,v)).astype('f'),'b2':np.zeros(v,'f')}
    tr,te=rows(); x,y=examples(tr); tx,ty=examples(te)
    before=metrics(p,tx,ty); t=time.monotonic(); m={k:np.zeros_like(a) for k,a in p.items()}; u={k:np.zeros_like(a) for k,a in p.items()}; step=0
    for epoch in range(16):
      idx=rng.permutation(len(y))
      for block in np.array_split(idx,40):
        xb,yb=x[block],y[block]; e,h,q=forward(p,xb); q[np.arange(len(block)),yb]-=1; q/=len(block)
        dh=(q@p['w2'].T)*(1-h*h); de=(dh@p['w1'].T).reshape(-1,E)
        grads={'w2':h.T@q,'b2':q.sum(0),'w1':e.T@dh,'b1':dh.sum(0),'emb':np.zeros_like(p['emb'])}
        np.add.at(grads['emb'],xb.ravel(),de); step+=1
        for k,g in grads.items():
          m[k]=.9*m[k]+.1*g; u[k]=.999*u[k]+.001*g*g
          p[k]-=.008*(m[k]/(1-.9**step))/(np.sqrt(u[k]/(1-.999**step))+1e-8)
    after=metrics(p,tx,ty); np.savez_compressed(WEIGHTS,**p,vocab=np.array(VOCAB))
    return {'train_sequences':len(tr),'heldout_sequences':len(te),'parameters':sum(a.size for a in p.values()),'initial':before,'trained':after,'seconds':time.monotonic()-t,'weight_bytes':WEIGHTS.stat().st_size,'sha256':hashlib.sha256(WEIGHTS.read_bytes()).hexdigest()}

def load():
    with np.load(WEIGHTS,allow_pickle=False) as f:
      assert list(f['vocab'])==VOCAB
      return {k:f[k] for k in ('emb','w1','b1','w2','b2')}

def generate(prompt,limit=12):
    words=prompt.split()
    if not words or any(w not in IDS for w in words): raise ValueError('Use known protocol vocabulary')
    p=load(); ctx=([0]*C+[IDS[w] for w in words])[-C:]; out=[]
    for _ in range(min(limit,32)):
      q=forward(p,np.array([ctx]))[2][0]; tok=int(q.argmax()); w=VOCAB[tok]
      if w in ('<end>','<pad>'): break
      out.append(w); ctx=ctx[1:]+[tok]
    return ' '.join(out)

def connect():
    c=sqlite3.connect(DB,timeout=15); c.execute('PRAGMA busy_timeout=15000'); return c

def initialize():
    with connect() as c:
      c.executescript('''CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY, topic TEXT UNIQUE, fact TEXT);
      CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, kind TEXT, payload TEXT, state TEXT DEFAULT 'queued', worker TEXT, result TEXT);
      CREATE TABLE IF NOT EXISTS mailbox(id INTEGER PRIMARY KEY, sender TEXT, task_id INTEGER UNIQUE, message TEXT);
      ''')
      c.executemany('INSERT OR IGNORE INTO memory(topic,fact) VALUES(?,?)',[('scope','Offline synthetic experiment; no external tools.'),('model','Small neural next-token protocol predictor.'),('policy','User starts finite work batches; results require review.')])

def worker(name):
    with connect() as c:
      while True:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute("SELECT id,kind,payload FROM tasks WHERE state='queued' ORDER BY id LIMIT 1").fetchone()
        if not row: c.commit(); return
        tid,kind,payload=row
        c.execute("UPDATE tasks SET state='running',worker=? WHERE id=?",(name,tid)); c.commit()
        try:
          if kind=='generate': result=generate(payload)
          elif kind=='recall':
            item=c.execute('SELECT fact FROM memory WHERE topic=?',(payload,)).fetchone(); result=item[0] if item else 'not found'
          else: raise ValueError('Unknown task kind')
          status='done'
        except Exception as e: result=str(e); status='failed'
        c.execute('BEGIN IMMEDIATE')
        c.execute('UPDATE tasks SET state=?,result=? WHERE id=?',(status,result,tid))
        c.execute('INSERT INTO mailbox(sender,task_id,message) VALUES(?,?,?)',(name,tid,result)); c.commit()

def batch():
    initialize()
    with connect() as c:
      start=c.execute('SELECT coalesce(max(id),0) FROM tasks').fetchone()[0]
      c.executemany('INSERT INTO tasks(kind,payload) VALUES(?,?)',[('generate',f'worker {r} status ready action check on source') for r in ROLES]+[('recall',x) for x in ('scope','model','policy')])
    ps=[mp.Process(target=worker,args=(f'worker-{i+1}',)) for i in range(3)]
    for p in ps:p.start()
    for p in ps:p.join(20)
    for p in ps:
      if p.is_alive():p.terminate();p.join();raise RuntimeError('Worker timed out')
      if p.exitcode:raise RuntimeError('Worker failed')
    with connect() as c:
      results=c.execute('SELECT id,kind,payload,state,worker,result FROM tasks WHERE id>? ORDER BY id',(start,)).fetchall()
      msg=c.execute('SELECT count(*) FROM mailbox WHERE task_id>?',(start,)).fetchone()[0]
    assert len(results)==11 and msg==11 and all(r[3]=='done' for r in results)
    return {'tasks':len(results),'mailbox_messages':msg,'workers_used':sorted({r[4] for r in results}),'results':results}

def restore():
    _,te=rows(); x,y=examples(te)
    with connect() as c:
      return {'model_sha256':hashlib.sha256(WEIGHTS.read_bytes()).hexdigest(),'heldout':metrics(load(),x,y),'memory_records':c.execute('SELECT count(*) FROM memory').fetchone()[0],'task_count':c.execute('SELECT count(*) FROM tasks').fetchone()[0],'mailbox_count':c.execute('SELECT count(*) FROM mailbox').fetchone()[0],'running_tasks':c.execute("SELECT count(*) FROM tasks WHERE state='running'").fetchone()[0]}

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('command',choices=['train','batch','restore']); a=ap.parse_args()
    print(json.dumps({'train':train,'batch':batch,'restore':restore}[a.command](),indent=2))
