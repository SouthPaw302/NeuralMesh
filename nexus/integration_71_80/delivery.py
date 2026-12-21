"""Operator-controlled reliable delivery on top of I70; no network listener."""
import json, secrets, sqlite3, sys, time, re
from pathlib import Path
from contextlib import closing
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integration_61_70'))
from transport import verify, ingest, crypt, need, canonical, fingerprint, sha_file, repo_id
from orchestrator import strict, hexstr

def epoch(t):
    need(type(t) is int and t>=0,'integer clock');return t

class Delivery:
    """A host-owned ledger. Acks attest durable I70 import, not remote agent reasoning."""
    def __init__(self,db,config,*,clock=time.time):
        self.db=Path(db);self.clock=clock
        strict(config,['revision','grants','keys','max_attempts','lease_seconds','enabled'])
        need(type(config['revision']) is int and config['revision']>=1,'revision')
        need(type(config['enabled']) is bool,'enabled')
        need(type(config['max_attempts']) is int and 1<=config['max_attempts']<=8,'attempts')
        need(type(config['lease_seconds']) is int and 1<=config['lease_seconds']<=120,'lease')
        grants=config['grants'];need(isinstance(grants,list) and len(grants)<=256,'grants')
        need(all(isinstance(g,list) and len(g)==2 and g[0]!=g[1] and all(repo_id(r)==r for r in g) for g in grants),'grant')
        need(len({tuple(g) for g in grants})==len(grants),'duplicate grant')
        keys=config['keys'];need(isinstance(keys,dict) and len(keys)<=64,'keys')
        pins=set()
        for r,k in keys.items():
            strict(k,['public','sha256','state'])
            need(repo_id(r)==r and hexstr(k['sha256'],64) and k['state'] in ('active','revoked'),'key')
            need(sha_file(k['public'])==k['sha256'] and k['sha256'] not in pins,'key pin/unique')
            pins.add(k['sha256'])
        self.config=json.loads(canonical(config))
        self.pin=fingerprint(self.config)
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('CREATE TABLE IF NOT EXISTS policy (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER, pin TEXT)')
            c.execute('CREATE TABLE IF NOT EXISTS outbox (id TEXT PRIMARY KEY, origin TEXT, dest TEXT, envelope TEXT, state TEXT, attempts INTEGER, lease TEXT, deadline INTEGER, ack TEXT)')
            old=c.execute('SELECT revision,pin FROM policy WHERE id=1').fetchone()
            if old:
                need(config['revision']>old[0] or (config['revision']==old[0] and self.pin==old[1]),'policy rollback/conflict')
            c.execute('INSERT OR REPLACE INTO policy VALUES(1,?,?)',(config['revision'],self.pin))
    def connect(self):
        return sqlite3.connect(self.db,timeout=15)
    def now(self):return epoch(int(self.clock()))
    def current(self,c,*,enabled=True):
        need(c.execute('SELECT revision,pin FROM policy WHERE id=1').fetchone()==(self.config['revision'],self.pin),'stale policy')
        if enabled:need(self.config['enabled'],'delivery disabled')
    def trusted(self):
        return {r:(k['public'],k['sha256']) for r,k in self.config['keys'].items() if k['state']=='active'}
    def authorized(self,origin,dest):
        need([origin,dest] in self.config['grants'],'directed grant')
        trust=self.trusted();need(origin in trust and dest in trust,'inactive key')
        return trust
    def enqueue(self,origin,envelope):
        dest=envelope['body']['destination'];now=self.now()
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE');self.current(c)
            t=self.authorized(origin,dest)
            b=verify(envelope,dest,self.config['grants'],t,now=now)
            need(b['origin']==origin,'origin scope')
            id=fingerprint(envelope);raw=canonical(envelope).decode()
            c.execute("INSERT OR IGNORE INTO outbox VALUES(?,?,?,?, 'queued',0,NULL,0,NULL)",(id,origin,dest,raw))
            return id
    def claim(self,origin,id):
        now=self.now()
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE');self.current(c)
            row=c.execute('SELECT dest,envelope,state,attempts,deadline FROM outbox WHERE id=? AND origin=?',(id,origin)).fetchone()
            need(row is not None,'unknown transfer');dest,raw,state,attempts,deadline=row
            need(state=='queued' or (state=='leased' and now>=deadline),'not claimable')
            e=json.loads(raw)
            # A policy change or expiration never permits a new send. A valid signed ack
            # may still reconcile an already delivered transfer, subject to current pins.
            if e['body']['expires']<=now or attempts>=self.config['max_attempts']:
                c.execute("UPDATE outbox SET state='exhausted',lease=NULL WHERE id=?",(id,))
                return {'state':'exhausted','id':id}
            verify(e,dest,self.config['grants'],self.authorized(origin,dest),now=now)
            lease=secrets.token_hex(16);end=min(now+self.config['lease_seconds'],e['body']['expires'])
            c.execute("UPDATE outbox SET state='leased',attempts=attempts+1,lease=?,deadline=? WHERE id=?",(lease,end,id))
            return {'state':'leased','id':id,'lease':lease,'deadline':end,'envelope':e}
    def release(self,origin,id,lease):
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE');self.current(c)
            n=c.execute("UPDATE outbox SET state='queued',lease=NULL,deadline=0 WHERE id=? AND origin=? AND state='leased' AND lease=?",(id,origin,lease)).rowcount
            need(n==1,'lease mismatch')
    def state(self,origin,id):
        with closing(self.connect()) as c,c:
            self.current(c,enabled=False)
            r=c.execute('SELECT dest,state,attempts,deadline FROM outbox WHERE id=? AND origin=?',(id,origin)).fetchone()
            need(r is not None,'unknown transfer')
            return dict(zip(('destination','state','attempts','deadline'),r))
    def receive(self,root,dest,envelope,private):
        origin=envelope['body']['origin'];now=self.now()
        # Serialize with policy updates on this host for the duration of receive.
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE');self.current(c)
            trust=self.authorized(origin,dest);public,pin=trust[dest]
            # Prove signing key matches current pinned destination BEFORE ingest.
            challenge={'v':1,'purpose':'nexus-i80-ack-key-check','destination':dest,'nonce':secrets.token_hex(16)}
            crypt(challenge,public,crypt(challenge,private))
            r=ingest(root,dest,envelope,self.config['grants'],trust,now=now)
            body={'v':1,'ack_type':'nexus-delivery','issued':now,'key_sha256':pin,'receipt':r['receipt']}
            return {'body':body,'signature':crypt(body,private)}
    def acknowledge(self,origin,id,ack):
        now=self.now()
        strict(ack,['body','signature']);b=ack['body']
        strict(b,['v','ack_type','issued','key_sha256','receipt'])
        receipt=b['receipt'];strict(receipt,['origin','destination','transfer','inserted','packets'])
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE');self.current(c)
            r=c.execute('SELECT dest,envelope,state,ack,attempts FROM outbox WHERE id=? AND origin=?',(id,origin)).fetchone()
            need(r is not None,'unknown transfer');dest,raw,state,old,attempts=r
            public,pin=self.authorized(origin,dest)[dest];e=json.loads(raw)
            need(b['v']==1 and b['ack_type']=='nexus-delivery' and b['key_sha256']==pin,'ack key/type')
            need(type(b['issued']) is int and e['body']['issued']-5<=b['issued']<e['body']['expires'] and b['issued']<=now+5 and now-b['issued']<=600,'ack time')
            need(receipt['origin']==origin and receipt['destination']==dest and receipt['transfer']==id,'ack binding')
            packets=[p['sha256'] for p in e['body']['packets']]
            need(receipt['packets']==packets and type(receipt['inserted']) is int and 0<=receipt['inserted']<=len(packets),'ack packet scope')
            crypt(b,public,ack['signature'])
            need(attempts>0,'transfer was never leased')
            if state=='acked':
                need(json.loads(old)['body']['receipt']==receipt,'conflicting ack')
                return {'id':id,'duplicate':True}
            c.execute("UPDATE outbox SET state='acked',ack=?,lease=NULL,deadline=0 WHERE id=?",(canonical(ack).decode(),id))
            return {'id':id,'duplicate':False}
    def backup(self,path):
        """Operator-only SQLite consistent copy; no keys exported."""
        p=Path(path);need(not p.exists(),'backup exists')
        with closing(self.connect()) as c,closing(sqlite3.connect(p)) as target:
            self.current(c,enabled=False);c.backup(target)
        return sha_file(p)
