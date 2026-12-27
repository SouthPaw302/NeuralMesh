"""Fresh authored pilot set. Public fixtures and separate truth, commitment before inference."""
from __future__ import annotations
import random,json,pathlib,hashlib
HERE=pathlib.Path(__file__).resolve().parent
def dump(p,d):p.write_text(json.dumps(d,indent=2)+"\n")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hard():
 r=random.Random(11202776);out=[];gold={}
 for i in range(12):
  a,b,c=[r.randint(3,27)for _ in range(3)];key=f"GS2-H-{i+1:02}";kind=["arithmetic","expression","schema","extract"][i%4]
  if kind=="arithmetic":
   operation=(i//4)%3
   if operation==0:
    operation="remaining";q=f"A shipment has {a} crates of {b} units, and {c} units were removed. What is the count remaining?";ref="a*b-c";answer=a*b-c
   elif operation==1:
    operation="sum_product";q=f"Compute the product of the sum of {a} and {b} and the number {c}.";ref="(a+b)*c";answer=(a+b)*c
   else:
    operation="difference_product";q=f"Subtract {b} from {a}; then multiply that difference by {c}.";ref="(a-b)*c";answer=(a-b)*c
   spec={"operation":operation,"values":{"a":a,"b":b,"c":c},"expression":ref};gold[key]=answer
  elif kind=="expression":
   operation=(i//4)%3
   if operation==0:operation="scale_subtract";ref="x*4-y";q="Write an arithmetic expression using x and y: four times x minus y."
   elif operation==1:operation="square_add";ref="x*x+y";q="Write an arithmetic expression using x and y: the square of x plus y."
   else:operation="difference_scale";ref="(x-y)*5";q="Write an arithmetic expression using x and y: five times the difference of x and y."
   spec={"operation":operation,"reference":ref,"visible_tests":[{"x":r.randint(-9,9),"y":r.randint(-9,9)}for _ in range(6)]}
   gold[key]={"reference":ref,"blind_tests":[{"x":r.randint(-30,30),"y":r.randint(-30,30)}for _ in range(17)]}
  elif kind=="schema":
   rec={"item":f"item-{r.randrange(100,999)}","amount":a,"enabled":bool(b%2),"label":f"batch-{c}"}
   mapping={"name":"item","quantity":"amount","in_service":"enabled"} if (i//4)%2==0 else {"id":"label","count":"amount","active":"enabled"}
   q=f"Transform {json.dumps(rec)} using the exact destination-to-source mapping {json.dumps(mapping)}. Preserve all value types.";spec={"record":rec,"mapping":mapping};gold[key]={d:rec[s]for d,s in mapping.items()}
  else:
   rec={"site":f"site-{r.randrange(100,999)}","temperature":a,"status":r.choice(["offline","ready","waiting"]),"confirmed":bool(b%2)}
   field=["temperature","status","site"][(i//4)%3];q=f"Read this record only: {json.dumps(rec)}. What is the exact value of {field}?";spec={"record":rec,"field":field};gold[key]=rec[field]
  out.append({"id":key,"kind":kind,"prompt":q,"spec":spec})
 return out,gold
# Authored synthetic evidence pairs; do not use exact-label lookup in runtime.
CAL=[
("The test article was approved before the pilot.","A: The pilot began Tuesday. B: Approval was granted Monday.","supported",["A","B"]),
("The tablet stayed online all morning.","A: The tablet disconnected between 09:02 and 09:30. B: The tablet reconnected.","contradicted",["A"]),
("The crate contains brass.","A: The crate weighs 12 kg. B: The label is smudged.","insufficient",[]),
("Every enrolled student attended the workshop.","A: The roster contains Ria, Len and Bo. B: Ria and Len attended; Bo was absent.","contradicted",["A","B"]),
("The train reached the station after noon.","A: The train arrived at 12:40 local time. B: Its scheduled arrival was 11:55.","supported",["A"]),
("The battery caused the failure.","A: The device stopped at 08:00. B: The cause has not been determined.","insufficient",[]),
("Both teams completed the same task.","A: Team A finished sorting the samples. B: Team B also finished sorting the samples.","supported",["A","B"]),
("The display was repaired on Friday.","A: The display was inspected Friday. B: The repair is scheduled for Monday.","contradicted",["B"]),
("The visitor was the owner of the house.","A: A visitor opened the gate. B: No identification was recorded.","insufficient",[]),
("The price was reduced before the order was placed.","A: A discount was published at 09:00. B: The order was placed at 10:00.","supported",["A","B"]),
("The red book never left the room.","A: The red book was carried from the room at 15:00. B: It was returned later.","contradicted",["A"]),
("Rain was the reason the game stopped.","A: The game stopped at 16:00. B: The official did not record a reason.","insufficient",[])]
HOLD=[
("The delivery arrived before the office opened.","A: A receipt records delivery at 07:40. B: The office began accepting visitors at 08:00.","supported",["A","B"]),
("The bridge inspection proved there was no damage.","A: Inspectors examined the north approach only. B: They did not inspect the rest of the bridge.","insufficient",[]),
("The two reports agree on the number of missing packages.","A: The first report records three missing packages. B: The second records five missing packages.","contradicted",["A","B"]),
("The applicant submitted both required forms.","A: Form P was received from the applicant. B: Form Q was also received from the applicant.","supported",["A","B"]),
("The server was restarted to install a security update.","A: A restart was logged at 19:20. B: The log does not describe the reason.","insufficient",[]),
("The workshop admitted only registered guests.","A: Each attendee was checked against a roster. B: Two unregistered guests were admitted as exceptions.","contradicted",["B"]),
("The second test happened after the first test.","A: The first test finished January 8. B: The second test started January 10.","supported",["A","B"]),
("The manufacturer replaced the failed component.","A: The manufacturer examined the component. B: A replacement was recommended, but completion was not recorded.","insufficient",[]),
("No measurements were made during the outage.","A: The power outage lasted from 15:00 to 15:30. B: A manual pressure measurement was recorded at 15:12.","contradicted",["A","B"]),
("The museum had reopened by the time the family arrived.","A: The museum reopened at 10:00. B: The family arrived at 10:15.","supported",["A","B"]),
("The author of the unsigned letter was the mayor.","A: The unsigned letter praised the mayor. B: The sender is not identified.","insufficient",[]),
("The temperature fell throughout the observation period.","A: Temperature was 18 C at 08:00, 17 C at 09:00 and 20 C at 10:00. B: The observation ended at 10:00.","contradicted",["A"])]
def sem(rows,prefix):
 cases=[];gold={}
 for i,(claim,source,label,ids) in enumerate(rows):
  key=f"GS2-{prefix}-{i+1:02}";parts={}
  for x in source.split(" B: "):
   if x.startswith("A: "):parts["A"]=x[3:]
   else:parts["B"]=x
  cases.append({"id":key,"kind":"semantic","claim":claim,"sources":parts,"prompt":f"Claim: {claim}\nEvidence: "+json.dumps(parts)})
  gold[key]={"answer":label,"evidence":ids}
 return cases,gold
def main():
 h,hg=hard();s,sg=sem(HOLD,"S");c,cg=sem(CAL,"CAL")
 dump(HERE/"fixtures.json",{"schema":"GS2/fixture/1","calibration":c,"holdout":h+s})
 dump(HERE/"calibration_truth.json",cg);dump(HERE/"holdout_truth.json",{**hg,**sg})
 reg={"previous_commit":"a4057ddaea1a40a996f0b67da9c11984884c8d70","fixtures_sha256":sha(HERE/"fixtures.json"),"calibration_truth_sha256":sha(HERE/"calibration_truth.json"),"holdout_truth_sha256":sha(HERE/"holdout_truth.json"),"calibration":12,"holdout":24,"policies":["cortex_unverified","cortex_deterministic_verifier","deterministic_router","flat_review","fixed_det_triangles","adaptive_det_triangles"],"budget_generated":240,"retry_limit":2,"hard_gate":"zero wrong released deterministic values requiring exact checker; semantic results clearly provisional","promotion_gate":"Adaptive must match/beat Cortex + deterministic verifier correctness and abstention rate, no more wrong releases, median active inference and aggregate input+output tokens <= 110% of verifier control. Also compare matched direct routing and flat independent review; topology gain requires improvement over these controls, otherwise no claim of scientific superiority.","stop":"once evaluated, no retuning on this holdout; no production merge."}
 dump(HERE/"preregistration.json",reg);print(reg)
if __name__=="__main__":main()
