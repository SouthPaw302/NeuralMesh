"""Opt-in authenticated Pulse host; no caller-supplied path or auth bypass."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integration_21_30'))
from orchestrator import Host, OPS, require, strict
from network import Network
class PulseHost(Host):
    operations=OPS|{'pulse'}
    def __init__(self,root,policy,keys,pulse_policy,**kwargs):
        super().__init__(root,policy,keys,**kwargs)
        require(all(e in policy['exchange'] for e in pulse_policy['exchange']),'pulse exchange outside host grant')
        for repo in pulse_policy['projects']:self.brain(repo)
        self.network=Network(self.root/'pulse.sqlite',pulse_policy)
    def _run(self,b):
        if b['op']!='pulse':return super()._run(b)
        repo=b['repo'];a=b['args'];strict(a,['action','body']);k=a['action'];v=a['body']
        require(k in ('feed','read','consensus','subscribe','publish','remix','vote','metric'),'unknown pulse action')
        # Role comes from the authenticated I21 envelope, never the request payload.
        require(k in ('feed','read','consensus','subscribe') or b['role'] in ('specialist','swarm'),'pulse write role denied')
        if k=='feed':strict(v,[]);return self.network.feed(repo)
        if k=='read':strict(v,['node']);return self.network.read(repo,v['node'])
        if k=='consensus':strict(v,['nodes']);return self.network.consensus(repo,v['nodes'])
        if k=='remix':
            strict(v,['parents','op','audience']);return self.network.remix(repo,v['parents'],v['op'],v['audience'])
        if k=='metric':
            strict(v,['node']);return self.network.metric_to_brain(repo,v['node'],self.root)
        return self.network.append(repo,k,v)
