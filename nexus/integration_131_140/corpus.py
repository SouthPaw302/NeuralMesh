"""I131: authored protocol scenarios anchored to immutable repository sources.
Owner-authorized research corpus; no third-party prose or personal data."""
import hashlib, json
from pathlib import Path
COMMIT="90dc80ab7194fa4929a1033292a393b89c6c2e35"
CPU="nexus/integration_111_120/cpu_bridge.py"
PLAN="nexus/integration_01_10/MASTER_PLAN.md"
# answer, source, anchor, training, dev, held-out scenarios
FACTS=[
("32",CPU,"<32,'queue full'",["Maximum active jobs per repository?","What is the queue capacity including leases?","How many queued plus leased jobs are permitted?"],"What is the active CPU queue ceiling?",["A repo already has 31 queued and leased jobs. At how many does the next submit fail?","Count the maximum in-flight entries, ignoring done jobs."]),
("1800",CPU,"now+1800",["Lease lifetime in seconds?","How many seconds does a new claim last?","What duration is assigned to the CPU lease?"],"How long is an assignment valid in seconds?",["A claim occurs at t=100. What lease duration is added?","Give the time budget in seconds for a single leased job."]),
("256",CPU,"<=256,'token bound'",["Maximum requested generation tokens?","How many output tokens may a worker be asked to generate?","What is the max_tokens upper limit?"],"Which number caps an inference token request?",["A job requests 257 output tokens; what is the permissible maximum?","Give the largest valid generation length, not prompt length."]),
("6000",CPU,"<=6000,'prompt bound'",["Maximum prompt character length?","How many characters can the language prompt contain?","What is the prompt string length ceiling?"],"What is the maximum input text length?",["An inference prompt is 6001 characters. What limit did it exceed?","Return the character budget for language input."]),
("specialist",CPU,"'specialist' if op in ('cpu-claim','cpu-complete')",["Which role claims CPU work?","Identify the permitted completion role.","Which role may acquire and finish a CPU lease?"],"Who can submit a worker result?",["A chat principal wants to claim a job. What role is actually required?","Name the role for the worker side of the claim/complete pair."]),
("chat",CPU,"else 'chat'",["Which role submits CPU jobs?","Which role requests status?","Which role is allowed to enqueue tasks?"],"Identify the requester role.",["What role must an owner use to call cpu-status?","A new requester wants to enqueue but not claim a job; choose the role."]),
("typed-v1",CPU,"MODELS={'typed-v1'",["Which declared CPU model produces typed receipts?","Name the deterministic CPU task model.","Which model is assigned to checked rows?"],"What is the typed verifier model identifier?",["Select the model for a structured row rather than a text prompt.","Name the execution target whose job payload has row instead of prompt."]),
("done",CPU,"SET state='done'",["What state is persisted after accepted completion?","Which CPU state marks finished work?","What state follows successful receipt submission?"],"Which terminal state marks completion?",["The authenticated worker submits a valid result. What state is returned?","A job has a stored accepted result; give its final state."]),
("empty",CPU,"return {'state':'empty'}",["Which state is returned when no compatible job exists?","What does a claim return with no work?","State for zero matching queued jobs?"],"Which state signals nothing to claim?",["A worker advertises only typed-v1, but all queued jobs require language models. What is the claim state?","When no queued task matches the worker, what response state is used?"]),
("receipt",CPU,"strict(res,['receipt'])",["What key contains a typed completion result?","Name the sole field allowed in typed completion.","Which payload field is checked independently?"],"What key wraps a structured checked result?",["A typed worker sends an object with the verified computation. Name its required key.","Instead of answer text, what field is part of a typed completion?"]),
("90",CPU,"'expires':now+90",["What is signed request expiry interval in seconds?","How many seconds are added to the request issued time?","What is the validity window of a signed operation packet?"],"What is the signed message time-to-live?",["A signed gateway operation is issued now. What number is added for its expiry?","Return the request's expiry duration rather than the job lease duration."]),
("32",CPU,"len(key)>=32",["Minimum worker signing-key length in bytes?","What is the CPU key strength length floor?","How many bytes must the signing key contain?"],"Give minimum valid key size in bytes.",["A CPU_WORKER key decoded from hex has 31 bytes. What minimum is enforced?","What length floor applies to operator-supplied signing keys?"]),
("NeuralMesh",PLAN,"NeuralMesh remains the operational chat",["Which system owns scheduling and model selection?","Name the host for operational chat and swarms.","Which system retains existing operational orchestration?"],"Identify the operational host.",["An operator wants the existing scheduler, not the research runtime. Which system?","Which platform continues to own chat and Second Brain?"]),
("Nexus",PLAN,"Nexus remains the research lab",["Which system hosts portable research brains?","Identify the lab for experimental project models.","Which system is additive model research?"],"Name the portable project-brain lab.",["A researcher wants the experimental environment rather than the production scheduler. Name it.","Which runtime is responsible for project-brain research?"]),
("disabled",PLAN,"OpenAI API integration remains disabled",["What is the OpenAI API integration state?","Is paid OpenAI integration on or disabled?","Current OpenAI API configuration state?"],"What is the OpenAI integration setting?",["An experiment proposes paid OpenAI calls. What is the current integration status?","State the owner-defined OpenAI API setting."]),
("no",PLAN,"no main merge",["May this additive batch merge main? Reply yes or no.","Does research qualification authorize production integration? yes/no","Can this research batch silently merge production? yes/no"],"Is main merge part of the research batch? yes/no",["A checkpoint passes its tests. May it merge main automatically? yes/no","May research source publication modify main without a separate approval? yes/no"])
]
def build(root):
 rows=[]; sources={}
 for i,(a,path,anchor,train,dev,test) in enumerate(FACTS):
  source=(Path(root)/path).read_bytes()
  assert anchor in source.decode(),(path,anchor)
  # Local fetched text has at most an extra trailing newline. Git source commit remains authoritative.
  sources[path]=hashlib.sha256(source).hexdigest()
  for split,questions in [('train',train),('dev',[dev]),('holdout',test)]:
   for j,q in enumerate(questions):
    rows.append(dict(id=f'{split}-{i:02}-{j}',fact=i,q=q,a=a,source=path,anchor=anchor,group='cpu' if path==CPU else 'architecture',split=split))
 assert len({r['q'].casefold() for r in rows})==len(rows)
 return dict(commit=COMMIT,sources=sources,scope='authored source-backed paraphrases and scenarios; not external blind data; no license grant for unrelated content',rows=rows)
if __name__=='__main__':
 import sys
 Path(sys.argv[2]).write_text(json.dumps(build(sys.argv[1]),indent=2))
