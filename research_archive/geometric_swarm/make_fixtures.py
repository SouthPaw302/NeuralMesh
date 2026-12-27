"""Deterministic authored public task fixtures, separate training and blind test seeds."""
import random,json,pathlib,hashlib
from core import canonical,digest
def make(seed,n,prefix):
 r=random.Random(seed);cases=[];truth={}
 names=["Orchid","Cedar","Maple","Pine","Juniper","Aspen","Willow","Birch","Spruce","Alder"]
 for i in range(n):
  k=["arithmetic","extract","schema","expression"][i%4];name=f"{prefix}-{i+1:02}"
  a,b,c=[r.randint(2,18) for _ in range(3)];label=r.choice(names)+str(r.randint(11,99))
  if k=="arithmetic":
   mode=(i//4)%3
   if mode==0:q=f"Calculate {a} times {b}.";expr="a*b";val=a*b;vals={"a":a,"b":b}
   elif mode==1:q=f"A shelf has {a} boxes with {b} objects each. Another {c} objects are removed. How many remain?";expr="a*b-c";val=a*b-c;vals={"a":a,"b":b,"c":c}
   else:q=f"Calculate ({a} + {b}) times {c}.";expr="(a+b)*c";val=(a+b)*c;vals={"a":a,"b":b,"c":c}
   s={"expression":expr,"values":vals};truth[name]=val
  elif k=="extract":
   rec={"station":label,"count":a,"city":r.choice(["Reno","Lima","Oslo","Quito","Dover"]),"active":bool(b%2)}
   field=["station","city","count"][(i//4)%3];q=f"Read only this record: {json.dumps(rec)}. What is the exact value of the field {field}?"
   s={"record":rec,"field":field};truth[name]=rec[field]
  elif k=="schema":
   rec={"name":label,"quantity":a,"enabled":bool(b%2)}
   mapping={"id":"name","units":"quantity","active":"enabled"} if i%8==2 else {"item":"name","count":"quantity"}
   q=f"Transform this JSON record: {json.dumps(rec)}. Use exactly these destination-to-source field mappings: {json.dumps(mapping)}. Preserve the original value types."
   s={"record":rec,"mapping":mapping};truth[name]={d:rec[x]for d,x in mapping.items()}
  else:
   variant=(i//4)%3
   if variant==0:ref="x*2+y";q="Return an arithmetic expression using only x and y, for twice x plus y."
   elif variant==1:ref="(x+y)*3";q="Return an arithmetic expression using only x and y, for three times the sum of x and y."
   else:ref="x*x-y";q="Return an arithmetic expression using only x and y, for the square of x minus y."
   visible=[{"x":r.randint(-5,8),"y":r.randint(-5,8)}for _ in range(5)]
   blind=[{"x":r.randint(-25,25),"y":r.randint(-25,25)}for _ in range(17)]
   s={"reference":ref,"visible_tests":visible,"blind_tests":blind};truth[name]={"reference":ref,"blind_tests":blind}
  cases.append({"id":name,"kind":k,"prompt":q,"spec":s})
 return cases,truth
def main():
 root=pathlib.Path(__file__).resolve().parent
 cal,ct=make(729144,16,"cal");hold,ht=make(390619,20,"hold")
 # Separate blind cases for expression checker from the worker-facing fixture.
 public=[]
 for t in [*cal,*hold]:
  x={**t,"spec":{k:v for k,v in t["spec"].items() if k!="blind_tests"}}
  public.append(x)
 d={"schema":"GS/fixtures/1","calibration":public[:len(cal)],"holdout":public[len(cal):]}
 truth={"schema":"GS/truth/1","calibration":ct,"holdout":ht}
 (root/"fixtures.json").write_text(json.dumps(d,indent=2)+"\n")
 (root/"sealed_truth.json").write_text(json.dumps(truth,indent=2)+"\n")
 prereg={"schema":"GS/preregistration/1","fixtures_sha256":hashlib.sha256((root/"fixtures.json").read_bytes()).hexdigest(),"truth_sha256":hashlib.sha256((root/"sealed_truth.json").read_bytes()).hexdigest(),"calibration_cases":16,"holdout_cases":20,"policies":["direct_cortex","independent_solvers","legacy_allocator","fixed_triangles","adaptive_triangles"],"per_case_generated_token_ceiling":240,"max_attempts":3,"engineering_gate":"zero accepted wrong hard-checkable claims; complete lineage; no cycles; permutation/arrival invariance; failure/replay rejection","scientific_gate":"adaptive accuracy must at least match strongest measured non-geometric baseline and reduce false accepts or median elapsed vs fixed; otherwise hypothesized advantage not supported","stop_rule":"single frozen holdout run; report failures, no parameter retuning on holdout"}
 (root/"preregistration.json").write_text(json.dumps(prereg,indent=2)+"\n")
 print(prereg)
if __name__=="__main__":main()
