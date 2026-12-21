"""Opt-in project specialist execution: verified router, bounded DSP and typed workers."""
import json, sqlite3, sys, time
from contextlib import closing
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integration_41_50'))
from host import PulseHost
from network import Network,transform,metric,need,canonical,fingerprint,write_wav
from lab_runtime import NeuralRouter,sha_file
from engine import checked
from orchestrator import require,strict

CATALOG={
 'living-fx':{'domain':'music','type':'vector','kind':'threshold','description':'compare value against threshold'},
 'math-analysis':{'domain':'math','type':'vector','kind':'descriptive','description':'mean median variance'},
 'software-digest':{'domain':'software','type':'text','kind':'digest','description':'sha256 checksum'}}
def check_router(router_path,expected):
    need(sha_file(router_path)==expected,'router hash mismatch')
    return NeuralRouter.load(router_path)

def plan(model,specialist,node,target=None):
    spec=CATALOG[specialist]
    need(node['domain']==spec['domain'] and node['artifact']['type']==spec['type'],'specialist input mismatch')
    pred=model.predict(spec['description'])
    need(pred==spec['kind'],'learned router abstained or disagreed; no execution')
    result={'kind':pred,'op':None}
    if specialist=='living-fx':
        need(type(target) is int and 1<=target<=30000,'target peak bound')
        before=metric(node['artifact'])['peak'];need(before>0,'silent source')
        # Enumerate bounded gain choices, select independently measurable closest peak.
        g=min(range(0,201),key=lambda x:(abs(metric(transform([node['artifact']],{'name':'gain','value':x}))['peak']-target),abs(x-100),x))
        op={'name':'gain','value':g};a=transform([node['artifact']],op);after=metric(a)['peak']
        need(abs(after-target)<abs(before-target),'no objective improvement')
        result.update(op=op,before_peak=before,after_peak=after,target=target,payload={'value':abs(before-target)-abs(after-target),'limit':1})
    elif specialist=='math-analysis':
        need(target is None,'unexpected target');result['payload']={'values':node['artifact']['data'][:32]}
    else:
        need(target is None,'unexpected target');result['payload']={'text':node['artifact']['data']}
    return result

class SpecialistHost(PulseHost):
    operations=PulseHost.operations|{'specialist-run','specialist-status'}
    def __init__(self,root,policy,keys,pulse_policy,registry,router_path,router_sha,**kwargs):
        super().__init__(root,policy,keys,pulse_policy,**kwargs)
        self.registry={r:tuple(v) for r,v in registry.items()}
        need(all(r in pulse_policy['projects'] and all(k in CATALOG for k in v) for r,v in self.registry.items()),'registry invalid')
        self.router=check_router(router_path,router_sha);self.router_sha=router_sha
        self.jobs=self.root/'specialists.sqlite'
        with closing(sqlite3.connect(self.jobs)) as c,c:
            c.execute('CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL)')
            cfg=fingerprint({'registry':self.registry,'router':router_sha})
            c.execute('INSERT OR IGNORE INTO config VALUES(1,?)',(cfg,))
            need(c.execute('SELECT digest FROM config').fetchone()[0]==cfg,'registry/model changed: review required')
            c.execute('CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, repo TEXT, state TEXT, receipt TEXT)')
    def _run(self,b):
        if b['op'] not in ('specialist-run','specialist-status'):return super()._run(b)
        r=b['repo'];a=b['args']
        if b['op']=='specialist-status':
            strict(a,['job']);need(isinstance(a['job'],str) and len(a['job'])==64,'job')
            with closing(sqlite3.connect(self.jobs)) as c:
                x=c.execute('SELECT state,receipt FROM runs WHERE id=? AND repo=?',(a['job'],r)).fetchone()
            return None if x is None else {'state':x[0],'receipt':json.loads(x[1]) if x[1] else None}
        strict(a,['specialist','node','target','audience'])
        k=a['specialist'];require(b['role'] in ('specialist','swarm') and k in self.registry.get(r,()),'specialist denied')
        need(isinstance(a['audience'],list) and len(a['audience'])<=8 and len(set(a['audience']))==len(a['audience']),'audience')
        node=self.network.read(r,a['node']);p=plan(self.router,k,node,a['target'])
        need(p['op'] is not None or a['audience']==[],'no artifact audience for analytical jobs')
        # Stable job ID independent of request nonce. Reserve before effects; no hidden retries.
        j=fingerprint({'repo':r,'args':a,'model':self.router_sha})
        with closing(sqlite3.connect(self.jobs)) as c,c:
            c.execute('BEGIN IMMEDIATE')
            old=c.execute('SELECT state,receipt FROM runs WHERE id=?',(j,)).fetchone()
            if old:
                need(old[0]=='done','incomplete reservation; reconcile manually')
                return json.loads(old[1])
            need(c.execute('SELECT count(*) FROM runs').fetchone()[0]<64,'job budget')
            c.execute("INSERT INTO runs VALUES(?,?,'reserved',NULL)",(j,r))
        # Publish only a reproducible transform; network verifies lineage and audience.
        output=self.network.remix(r,[a['node']],p['op'],a['audience']) if p['op'] else None
        if output:need(self.network.read(r,output)['metric']['peak']==p['after_peak'],'metric mismatch')
        row={'id':'specialist-'+j[:48],'kind':p['kind'],'description':CATALOG[k]['description'],'payload':p['payload']}
        packet=self.brain(r).execute(row,role='specialist')
        need(checked(row,packet['data']['receipt']),'reference verification failure')
        receipt={'job':j,'repo':r,'specialist':k,'input':a['node'],'output':output,'router_sha256':self.router_sha,'plan':p,'packet':packet,'activated_model':False}
        with closing(sqlite3.connect(self.jobs)) as c,c:
            c.execute("UPDATE runs SET state='done',receipt=? WHERE id=?",(canonical(receipt).decode(),j))
        return receipt
    def completed(self):
        with closing(sqlite3.connect(self.jobs)) as c:return [json.loads(x[0]) for x in c.execute("SELECT receipt FROM runs WHERE state='done' ORDER BY id")]
