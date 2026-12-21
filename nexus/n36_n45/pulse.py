"""AetherStream experimental lineage, not a broadcast network or autonomous publisher."""
import json
from lab import fingerprint, canonical
DOMAINS={'music':'human-preference','media':'human-preference','software':'test-result','math':'proof-check','science':'reproduction'}
def create(domain,artifact_sha,parents=(),*,operator):
    if domain not in DOMAINS or not isinstance(operator,str) or not 1<=len(operator)<=80:raise ValueError('domain/operator')
    def digest(s):return isinstance(s,str) and len(s)==64 and all(c in '0123456789abcdef' for c in s)
    if not digest(artifact_sha) or len(parents)>8 or len(set(parents))!=len(parents) or not all(digest(p) for p in parents):raise ValueError('lineage digest')
    d={'domain':domain,'artifact_sha':artifact_sha,'parents':sorted(parents),'operator':operator}
    return {'data':d,'sha256':fingerprint(d)}
def feedback(node,criterion,observation,evidence_sha):
    d=node['data']
    if create(d['domain'],d['artifact_sha'],d['parents'],operator=d['operator'])!=node:raise ValueError('node integrity')
    if criterion!=DOMAINS[d['domain']] or not isinstance(observation,str) or not 1<=len(observation)<=1000:raise ValueError('criterion mismatch')
    if not isinstance(evidence_sha,str) or len(evidence_sha)!=64 or any(c not in '0123456789abcdef' for c in evidence_sha):raise ValueError('evidence digest')
    v={'node':node['sha256'],'criterion':criterion,'observation':observation,'evidence_sha':evidence_sha,'verified':False}
    return {'data':v,'sha256':fingerprint(v)}
