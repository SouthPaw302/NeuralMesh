"""Additive, authenticated, read-only NeuralMesh research extension.
Uses existing Nexus signed gateway, repository binding and per-repo grant.
No model activation, path exposure, shell operations, dispatch or training via HTTP.
"""
import argparse,json,sys,os
from pathlib import Path
from contextlib import closing
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'integration_111_120'),str(HERE.parent/'integration_146_150'),str(HERE.parent/'integration_141_145')]
from cpu_bridge import CPUHost,server,from_config,strict,require
from experiments import verify
from lab_runtime import open_project,name
def research_state(brain):
    with closing(brain.connect()) as c:
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        jobs=dict(c.execute('SELECT state,count(*) FROM experiments_v5 GROUP BY state')) if 'experiments_v5' in tables else {}
        count=c.execute('SELECT count(*) FROM model_catalog_v1').fetchone()[0] if 'model_catalog_v1' in tables else 0
        records=[json.loads(r[0]) for r in c.execute('SELECT record FROM model_catalog_v1 ORDER BY anchor LIMIT 20')] if count else []
    models=[];budget=64*1024**2
    for r in records:
        a=r['anchor'];owned=r['source']==brain.project;store=brain.root/('experiment-artifacts' if owned else 'catalog-artifacts')
        integrity=False
        try:
            files=r['manifest']['files'];size=sum(v['bytes'] for v in files.values())
            if 0<size<=budget and all((store/a/n).stat().st_size==v['bytes'] for n,v in files.items()):
                budget-=size;integrity=verify(store/a,a)==r['manifest']
        except (ValueError,KeyError,OSError):pass
        models.append({'anchor':a,'source':r['source'],'backend':r['receipt']['backend'],'integrity':integrity,'activation':'review-only'})
    return {'schema':'NEXUS/RESEARCH-STATUS/1','project':brain.project,'jobs':jobs,'model_count':count,'models':models,'truncated':count>len(models),'training_enabled_via_gateway':False,'openai_enabled':False}
class ResearchHost(CPUHost):
    operations=CPUHost.operations|{'research-status'}
    def _run(self,b):
        if b['op']!='research-status':return super()._run(b)
        strict(b['args'],[]);require(b['role']=='chat','owner status role required')
        brain=self.brain(b['repo'])
        # The operator may explicitly expose a separate owner-only vault, never a caller path.
        vault=os.environ.get('NEXUS_RESEARCH_VAULT_PROJECT')
        if vault and b['repo']=='southpaw302/neuralmesh':brain=open_project(self.root,name(vault))
        return research_state(brain)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',required=True);p.add_argument('--port',type=int,default=9180);q=p.parse_args()
    server(from_config(q.config,host_class=ResearchHost),q.port).serve_forever()
