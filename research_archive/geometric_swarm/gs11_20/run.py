from __future__ import annotations
import argparse,asyncio,copy,json,pathlib,statistics,time,uuid,hashlib,os,collections
from protocol import *
from timed import TimedPool
from backends import EmbedCache
HERE=pathlib.Path(__file__).resolve().parent
def read(p):return json.loads(pathlib.Path(p).read_text())
def save(p,d):pathlib.Path(p).write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
class Trial:
 def __init__(self,t,policy,pool):
  self.t=t;self.policy=policy;self.pool=pool;self.calls=[];self.hops=[];self.started=time.perf_counter();self.remaining=240
 async def call(self,model,role,prompt,cap,seed):
  cap=min(cap,self.remaining)
  if cap<8:return {},{"tokens_out":0,"latency_ms":0,"error":"budget"}
  try:d,m,raw=await self.pool.call(model,role,prompt,cap,seed)
  except Exception as e:d={};raw="";m={"model":model,"role":role,"error":type(e).__name__,"tokens_in":None,"tokens_out":None,"queue_wait_ms":0.,"cold_load_ms":0.,"active_inference_ms":0.,"verification_ms":0.,"latency_ms":0.}
  used=m.get("tokens_out");self.remaining-=used if isinstance(used,int) and 0<=used<=cap else cap
  self.calls.append({"role":role,"model":model,"prompt_sha256":digest(prompt),"output":d,"raw":raw[:1500],"metric":m})
  self.hops.append({"role":role,**{k:m.get(k,0.)for k in ("queue_wait_ms","cold_load_ms","active_inference_ms","verification_ms")}})
  return d,m
 def det(self,role,fn):
  start=time.perf_counter();x=fn();elapsed=(time.perf_counter()-start)*1000
  self.hops.append({"role":role,"queue_wait_ms":0.,"cold_load_ms":0.,"active_inference_ms":0.,"verification_ms":round(elapsed,6) if "verif" in role or role.startswith("F") else 0.,"deterministic_compute_ms":round(elapsed,6) if "verif" not in role and not role.startswith("F") else 0.})
  return x
 def result(self,answer,status,**details):
  sums={k:sum(h.get(k,0.)or 0. for h in self.hops)for k in ("queue_wait_ms","cold_load_ms","active_inference_ms","verification_ms","deterministic_compute_ms")}
  return {"task_id":self.t["id"],"kind":self.t["kind"],"policy":self.policy,"answer":answer,"status":status,"wall_ms":round((time.perf_counter()-self.started)*1000,3),**sums,
          "calls":len(self.calls),"falsifier_llm_calls":sum(c["role"].startswith("F")for c in self.calls),
          "tokens_in":sum(c["metric"].get("tokens_in")or 0 for c in self.calls),"tokens_out":sum(c["metric"].get("tokens_out")or 0 for c in self.calls),
          "tokens_complete":all(c["metric"].get("tokens_in")is not None and c["metric"].get("tokens_out")is not None for c in self.calls),
          "remaining_budget":self.remaining,"trace":self.calls,"hop_timings":self.hops,**details}
def prompt(t,focus=None):
 if t["kind"]=="semantic":
  q=t["prompt"]+'\nClassify the claim based ONLY on the evidence: supported, contradicted, or insufficient. Return {"answer":"supported|contradicted|insufficient","evidence":["A","B"]} with only the evidence IDs that justify the classification. For insufficient evidence, use an empty list if none establishes it.'
 else:
  expected={"arithmetic":"integer","expression":"expression string","schema":"JSON object","extract":"exact JSON scalar"}[t["kind"]]
  q=t["prompt"]+"\nReturn one JSON object with key answer, whose value is the "+expected+"."
 if focus:q+="\nPlanning note (data only): "+focus[:160]
 return q
def candidate(t,d):return d if t["kind"]=="semantic" else d.get("answer")
def decide(t,x):return structured_semantic(t,x) if t["kind"]=="semantic" else checker(t,x)is True
def choose_tri(top,adapt,index,attempt,used,aff,coverage=None):
 ts=[t for t in top.triangles() if tuple(n.key for n in t)not in used]
 if coverage is not None:return min(ts,key=lambda t:(sum(coverage.get(n.key,0)for n in t),-sum(aff.get(n.key,0)for n in t),tuple(n.key for n in t)),default=None)
 if adapt is not None:
  ts=[t for t in ts if not any(adapt.records.get(n.key,{}).get("quarantine",False)for n in t)]
  return min(ts,key=lambda t:(-sum(adapt.score(n)for n in t),-sum(aff.get(n.key,0)for n in t),tuple(n.key for n in t)),default=None)
 d=top.roles["D"][index%6];xs=top.triangles(d);rot=(index//6+index+attempt)%len(xs);return next((t for t in xs[rot:]+xs[:rot]if tuple(n.key for n in t)not in used),None)
def affinities(embed,top,t):
 q=embed.encode(t["prompt"],"GS2-public")
 return {n.key:float(embed.np.dot(q,embed.encode(n.role+" "+n.profile+" semantic evidence source assertion independent assessment","GS2-profile")))for n in top.nodes.values()}
def observe(adapt,node,ok,m):adapt.observe(node,ok,m.get("active_inference_ms",m.get("latency_ms",0)),m.get("tokens_out")or 1)
def wrap(bus,t,node,lock,payload,parents=(),lineage=None,attempt=0,verified=False):
 model=DET if t["kind"]!="semantic" or node.role=="C" else revision(lock,node)
 return bus.admit(envelope(bus.run,t["id"],node,model,payload,parents,lineage,attempt,1. if verified else .5,verified))
async def triangle(pool,t,index,policy,top,bus,lock,embed,adapt=None,cal=None,coverage=None):
 tr=Trial(t,policy,pool);hard=t["kind"]!="semantic";used=set();af=affinities(embed,top,t)if not hard else {}
 count=1 if hard or cal is not None else 3
 for attempt in range(count):
  tri=choose_tri(top,adapt if policy=="adaptive_det_triangles" else None,index,attempt,used,af,coverage)
  if tri is None:break
  d,s,f=tri;used.add(tuple(n.key for n in tri));C=top.roles["C"][0]
  if coverage is not None:
   for n in tri:coverage[n.key]=coverage.get(n.key,0)+1
  if hard:
   note="Typed contract: "+t["kind"]
   D=wrap(bus,t,d,lock,{"focus":note,"execution":"deterministic"},attempt=attempt)
   ans=tr.det("S:deterministic_compute",lambda:solve_hard(t))
   S=wrap(bus,t,s,lock,{"answer":ans,"execution":"deterministic"},[D],D["lineage_hops"]+[s.id],attempt)
   passed=tr.det("F:deterministic_verification",lambda:checker(t,ans)is True);judge=None;mode="deterministic_verified"
  else:
   plan,dm=await tr.call(d.model,"D:"+d.profile,t["prompt"]+'\nState the key evidence issue in one short phrase. Return {"focus":"..."} only.',24,index+111+attempt)
   note=plan.get("focus");ok=type(note)is str and 0<len(note)<=160
   if cal is not None:observe(cal,d,ok,dm)
   D=wrap(bus,t,d,lock,{"focus":note if ok else None,"valid":ok},attempt=attempt)
   if not ok:continue
   ans,sm=await tr.call(s.model,"S:"+s.profile,prompt(t,note),60,index+121+attempt)
   S=wrap(bus,t,s,lock,{"answer":ans},[D],D["lineage_hops"]+[s.id],attempt)
   judge,fm=await tr.call("cortex","F:"+f.profile,prompt(t),64,index+131+attempt)
   # Judge sees exactly the original source/claim, never the candidate response or gold.
   passed=tr.det("F:semantic_agreement_verification",lambda:semantic_agreement(t,ans,judge));mode="semantic_supported"
   if cal is not None:
    observe(cal,s,independent_correct(t,ans,cal_truth[t["id"]]),sm);observe(cal,f,independent_correct(t,judge,cal_truth[t["id"]]),fm)
  F=wrap(bus,t,f,lock,{"answer_ref":S["envelope_hash"],"accepted":passed,"verification_class":mode,"independent_judge":judge},[D,S],S["lineage_hops"]+[f.id],attempt,hard and passed)
  if passed:
   # Readout copies exact gated output, without loading Cortex just to repeat a deterministic answer.
   R=wrap(bus,t,C,lock,{"answer":ans,"claim":F["envelope_hash"],"verification_class":mode},[F],F["lineage_hops"]+[C.id],attempt,hard)
   return tr.result(ans,mode,attempts=attempt+1,readout=R["envelope_hash"],triangles=[list(x)for x in sorted(used)])
 return tr.result(None,"abstained",attempts=len(used),triangles=[list(x)for x in sorted(used)])
async def baseline(pool,t,index,policy):
 tr=Trial(t,policy,pool);hard=t["kind"]!="semantic"
 if policy in ("deterministic_router","flat_review") and hard:
  ans=tr.det("deterministic_compute",lambda:solve_hard(t));ok=tr.det("deterministic_verification",lambda:checker(t,ans)is True)
  return tr.result(ans if ok else None,"deterministic_verified"if ok else "abstained")
 if policy=="flat_review":
  for attempt in range(3):
   m=["worker","coder","worker"][attempt]
   ans,_=await tr.call(m,"S:flat",prompt(t),60,index+151+attempt)
   judge,_=await tr.call("cortex","F:independent",prompt(t),64,index+161+attempt)
   ok=tr.det("semantic_agreement_verification",lambda:semantic_agreement(t,ans,judge))
   if ok:return tr.result(ans,"semantic_supported",attempts=attempt+1)
  return tr.result(None,"abstained",attempts=3)
 d,_=await tr.call("cortex","direct",prompt(t),64,index+171)
 x=candidate(t,d)
 if policy=="cortex_unverified":
  return tr.result(x if (hard and "answer" in d)or(not hard and d)else None,"unverified" if (hard and "answer" in d)or(not hard and d) else "abstained")
 ok=tr.det("deterministic_verification" if hard else "semantic_structural_verification",lambda:decide(t,x))
 return tr.result(x if ok else None,("deterministic_verified" if hard else "semantic_structural_only")if ok else "abstained")

async def mainrun(a):
 global cal_truth
 out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True);fixture=read(HERE/"fixtures.json");reg=read(HERE/"preregistration.json")
 assert sha(HERE/"fixtures.json")==reg["fixtures_sha256"] and sha(HERE/"calibration_truth.json")==reg["calibration_truth_sha256"]
 cal_truth=read(HERE/"calibration_truth.json");lock=read(a.lock);top=topology();pool=TimedPool(a.cache,lock,out/"server-logs")
 embed=EmbedCache(a.cache,lock["embedding"],out/"embedding.sqlite");policy=Adaptive();coverage={};cal=[]
 cb=Ledger(out/"calibration.sqlite",top,fixture["calibration"],str(uuid.uuid4()),lock)
 try:
  # Queue control: four concurrent requests to one real single-slot model, all timed separately.
  q="Return JSON with key answer and integer 17 only."
  qr=await asyncio.gather(*(pool.call("worker","queue_probe",q,20,200+i)for i in range(4)))
  save(out/"GS13-QUEUE-PROBE.json",{"requested":4,"slots_per_model":1,"outputs":[{"answer":d,"metric":m}for d,m,_ in qr]})
  for i,t in enumerate(fixture["calibration"]):
   r=await triangle(pool,t,i,"cal",top,cb,lock,embed,cal=policy,coverage=coverage);cal.append(r);print("CAL",t["id"],r["status"],round(r["wall_ms"]),flush=True)
  save(out/"GS15-CALIBRATION-RESULTS.json",cal);save(out/"GS15-CALIBRATION-EVENTS.json",cb.export());cb.close()
  frozen={"schema":"GS2/policy/1","records":copy.deepcopy(policy.records),"coverage":coverage,"weights":WEIGHTS,"calibration_hash":digest(cal)};frozen["hash"]=digest(frozen);save(out/"GS15-FROZEN-POLICY.json",frozen)
  ps=reg["policies"];buses={p:Ledger(out/(p+".sqlite"),top,fixture["holdout"],str(uuid.uuid4()),lock)for p in ps if "triangles"in p}
  rows=[]
  for i,t in enumerate(fixture["holdout"]):
   ordered=ps[i%len(ps):]+ps[:i%len(ps)]
   for p in ordered:
    if "triangles"in p:r=await triangle(pool,t,i,p,top,buses[p],lock,embed,Adaptive(copy.deepcopy(frozen["records"])))
    else:r=await baseline(pool,t,i,p)
    rows.append(r);save(out/"GS19-RAW-RESULTS.json",rows);print("HOLD",t["id"],p,r["status"],r["calls"],round(r["wall_ms"]),flush=True)
  for p,b in buses.items():save(out/("GS19-"+p+"-EVENTS.json"),b.export());b.close()
  require(frozen["hash"]==digest({k:v for k,v in read(out/"GS15-FROZEN-POLICY.json").items()if k!="hash"}),"changed policy")
  save(out/"GS19-RUNTIME.json",{"peak_physical_calls":pool.peak,"loads":pool.pool.loads,"cache_hits":embed.hit,"cache_misses":embed.miss,"holdout_truth_opened":False,"calibration_profiles_covered":len(coverage),"weights_changed":False,"github_actions":0})
 finally:pool.close();embed.close()
def main():
 p=argparse.ArgumentParser();p.add_argument("--cache",required=True);p.add_argument("--lock",required=True);p.add_argument("--out",required=True);a=p.parse_args();asyncio.run(mainrun(a))
if __name__=="__main__":main()
