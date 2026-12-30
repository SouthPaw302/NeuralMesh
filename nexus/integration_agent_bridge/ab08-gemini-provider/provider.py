"""Nexus Gemini research provider: local durable authorization/dispatch/receipt broker.
Transport is the authorized host connector or permitted UI, not an undocumented Gemini API.
No network, credential collection, shell execution or automatic provider dispatch in this module.
"""
import argparse, hashlib, json, re, sqlite3, uuid, datetime, os
from pathlib import Path
from contextlib import contextmanager
LIMIT=4096
IDENT=re.compile(r"[A-Za-z0-9_-]{1,64}\Z");HEX=re.compile(r"[0-9a-f]{64}\Z")
CAPABILITIES={
 "task.compute":{"route":"gemini-email","state":"qualified_host_transport","effect":"bounded_task"},
 "task.browser":{"route":"gemini-email","state":"qualified_browser_host_transport","effect":"bounded_task"},
 "task.research":{"route":"gemini-email","state":"qualified_host_transport","effect":"bounded_task"},
 "mcp.probe":{"route":"gemini-dev-ui","state":"qualified_read_only_ingress","effect":"read_only"},
 "task.files":{"route":"gemini-task-ui","state":"qualified_scoped_file_readback","effect":"bounded_task"},
 "channel.text":{"route":"owner_phone","state":"owner_confirmed_only","effect":"owner_action"},
 "workspace.cli":{"route":"official_oauth_cli","state":"not_configured","effect":"read_only"},
}
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def ident(x):return isinstance(x,str) and IDENT.fullmatch(x)
def req(condition,reason):
 if not condition:raise ValueError(reason)
def checked_text(x,max_bytes):
 req(isinstance(x,str) and x.strip() and len(x.encode())<=max_bytes,"invalid text")
 return x
def envelope(project,nonce,capability,classification,subject,body):
 req(ident(project) and ident(nonce),"project/nonce")
 req(capability in CAPABILITIES,"unknown capability")
 cap=CAPABILITIES[capability]
 req(classification in ("synthetic","public"),"private content not admitted")
 req(cap["route"] in ("gemini-email","gemini-dev-ui","gemini-task-ui"),"route not dispatchable")
 checked_text(subject,240);checked_text(body,LIMIT)
 req("\n" not in subject and "\r" not in subject,"invalid subject")
 return {"version":1,"project":project,"nonce":nonce,"capability":capability,"classification":classification,"route":cap["route"],"subject":subject,"body":body}
def parse_obj(s):return json.loads(s)
class Broker:
 def __init__(self,p,projects):
  self.projects=set(projects);req(self.projects and all(ident(x) for x in self.projects),"project allowlist")
  self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
  self.db.row_factory=sqlite3.Row
  self.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA busy_timeout=10000;
   CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, project TEXT NOT NULL, nonce TEXT NOT NULL, request TEXT NOT NULL,digest TEXT NOT NULL,state TEXT NOT NULL,approval TEXT,dispatch_key TEXT,transport_ref TEXT,ack TEXT,result TEXT, UNIQUE(project,nonce));
   CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT,job_id TEXT NOT NULL, kind TEXT NOT NULL,body TEXT NOT NULL,prev TEXT NOT NULL,hash TEXT NOT NULL);""")
 def close(self):self.db.close()
 @contextmanager
 def tx(self):
  self.db.execute("BEGIN IMMEDIATE")
  try:yield;self.db.commit()
  except BaseException:self.db.rollback();raise
 def row(self,j):
  r=self.db.execute("SELECT * FROM jobs WHERE id=?",(j,)).fetchone();req(r is not None and r["project"] in self.projects,"unknown or out-of-scope job");return r
 def event(self,j,kind,body):
  row=self.db.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
  prev=row[0] if row else "0"*64
  data={"job_id":j,"kind":kind,"body":body,"at":utc()}
  h=digest([prev,data]);self.db.execute("INSERT INTO events(job_id,kind,body,prev,hash) VALUES(?,?,?,?,?)",(j,kind,canonical(data).decode(),prev,h))
  return h
 def submit(self,env):
  req(isinstance(env,dict) and set(env)=={"version","project","nonce","capability","classification","route","subject","body"},"request schema")
  normalized=envelope(env["project"],env["nonce"],env["capability"],env["classification"],env["subject"],env["body"]);req(normalized==env,"request not canonical")
  req(env["project"] in self.projects,"project denied");h=digest(env)
  with self.tx():
   old=self.db.execute("SELECT * FROM jobs WHERE project=? AND nonce=?",(env["project"],env["nonce"])).fetchone()
   if old:req(old["digest"]==h,"idempotency conflict");return old["id"]
   j=str(uuid.uuid4());self.db.execute("INSERT INTO jobs(id,project,nonce,request,digest,state) VALUES(?,?,?,?,?,'pending_approval')",(j,env["project"],env["nonce"],canonical(env).decode(),h));self.event(j,"submitted",{"request_sha256":h});return j
 def approve(self,j,h,approval_ref):
  checked_text(approval_ref,256)
  with self.tx():
   r=self.row(j);req(h==r["digest"],"approval digest mismatch")
   if r["state"]=="approved":req(r["approval"]==approval_ref,"approval conflict");return
   req(r["state"]=="pending_approval","not approvable")
   self.db.execute("UPDATE jobs SET state='approved',approval=? WHERE id=?",(approval_ref,j));self.event(j,"approved",{"request_sha256":h,"approval_ref":approval_ref})
 def claim(self,j):
  # No second claim after dispatching. A crash/unknown send must be reconciled by a host, never retried blindly.
  with self.tx():
   r=self.row(j);req(r["state"]=="approved","not approved or already claimed")
   k=str(uuid.uuid4());e=parse_obj(r["request"]);self.db.execute("UPDATE jobs SET state='dispatching',dispatch_key=? WHERE id=?",(k,j));self.event(j,"dispatch_claimed",{"dispatch_key":k,"request_sha256":r["digest"]})
   return {"job_id":j,"dispatch_key":k,"request_sha256":r["digest"],"transport":e["route"],"to":"gemini@google.com" if e["route"]=="gemini-email" else None,"subject":e["subject"],"body":e["body"]}
 def sent(self,j,k,provider_ref):
  checked_text(provider_ref,256)
  with self.tx():
   r=self.row(j);req(k==r["dispatch_key"],"dispatch binding")
   if r["state"] in ("sent","acknowledged","completed"):
    req(r["transport_ref"]==provider_ref,"provider receipt conflict");return
   req(r["state"]=="dispatching","not dispatching")
   self.db.execute("UPDATE jobs SET state='sent',transport_ref=? WHERE id=?",(provider_ref,j));self.event(j,"sent",{"provider_ref":provider_ref})
 def acknowledge(self,j,k,provider_ref,ack):
  req(isinstance(ack,dict) and set(ack)=={"source","message_ref","task_ref","verified_by_host"},"ack schema")
  req(ack["source"] in ("google-email","gemini-browser") and ack["verified_by_host"] is True,"unverified ack")
  checked_text(ack["message_ref"],256);checked_text(ack["task_ref"],256)
  # Host verifies actual provider + authorized account before calling. This module does not authenticate Google.
  with self.tx():
   r=self.row(j);req(k==r["dispatch_key"] and provider_ref==r["transport_ref"],"receipt binding")
   c=canonical(ack).decode()
   if r["state"] in ("acknowledged","completed"):req(r["ack"]==c,"ack conflict");return
   req(r["state"]=="sent","not sent")
   self.db.execute("UPDATE jobs SET state='acknowledged',ack=? WHERE id=?",(c,j));self.event(j,"acknowledged",{"ack_sha256":digest(ack),"task_ref":ack["task_ref"]})
 def complete(self,j,k,task_ref,body,artifact_sha256):
  checked_text(body,8192);req(isinstance(artifact_sha256,str) and HEX.fullmatch(artifact_sha256),"artifact digest")
  # The output body is data only; never execute returned instructions.
  result={"task_ref":task_ref,"body":body,"body_sha256":hashlib.sha256(body.encode()).hexdigest(),"artifact_sha256":artifact_sha256}
  with self.tx():
   r=self.row(j);req(k==r["dispatch_key"] and r["ack"] is not None and task_ref==parse_obj(r["ack"])["task_ref"],"task binding")
   c=canonical(result).decode()
   if r["state"]=="completed":req(r["result"]==c,"completion conflict");return
   req(r["state"]=="acknowledged","not acknowledged");self.db.execute("UPDATE jobs SET state='completed',result=? WHERE id=?",(c,j));self.event(j,"completed",{"result_sha256":digest(result)})
 def uncertain(self,j,k,reason):
  checked_text(reason,256)
  with self.tx():
   r=self.row(j);req(k==r["dispatch_key"] and r["state"]=="dispatching","not active dispatch")
   self.db.execute("UPDATE jobs SET state='uncertain' WHERE id=?",(j,));self.event(j,"uncertain",{"reason":reason})
 def status(self,j):
  r=dict(self.row(j))
  for f in ("request","ack","result"):
   if r[f] is not None:r[f]=parse_obj(r[f])
  return r
 def verify(self):
  p="0"*64;n=0
  for r in self.db.execute("SELECT * FROM events ORDER BY seq"):
   data=parse_obj(r["body"]);req(data["job_id"]==r["job_id"] and data["kind"]==r["kind"] and r["prev"]==p and digest([p,data])==r["hash"],"event-chain damage")
   p=r["hash"];n+=1
  for row in self.db.execute("SELECT * FROM jobs"):
   req(digest(parse_obj(row["request"]))==row["digest"],"request tamper")
   ev=[parse_obj(x["body"]) for x in self.db.execute("SELECT body FROM events WHERE job_id=? ORDER BY seq",(row["id"],))]
   kinds=[x["kind"] for x in ev]
   expect={"pending_approval":["submitted"],"approved":["submitted","approved"],"dispatching":["submitted","approved","dispatch_claimed"],"sent":["submitted","approved","dispatch_claimed","sent"],"acknowledged":["submitted","approved","dispatch_claimed","sent","acknowledged"],"completed":["submitted","approved","dispatch_claimed","sent","acknowledged","completed"],"uncertain":["submitted","approved","dispatch_claimed","uncertain"]}
   req(kinds==expect[row["state"]],"state/event divergence")
   req(ev[0]["body"]["request_sha256"]==row["digest"],"request lineage")
   for event in ev:
    body=event["body"];kind=event["kind"]
    if kind=="approved":req(body["approval_ref"]==row["approval"] and body["request_sha256"]==row["digest"],"approval divergence")
    if kind=="dispatch_claimed":req(body["dispatch_key"]==row["dispatch_key"] and body["request_sha256"]==row["digest"],"dispatch divergence")
    if kind=="sent":req(body["provider_ref"]==row["transport_ref"],"provider divergence")
    if kind=="acknowledged":req(body["ack_sha256"]==digest(parse_obj(row["ack"])),"ack divergence")
    if kind=="completed":req(body["result_sha256"]==digest(parse_obj(row["result"])),"result divergence")
  return {"events":n,"head_sha256":p,"scope":"local hash chain; external HS witness required for authenticity/truncation"}
def main():
 os.umask(0o077)
 p=argparse.ArgumentParser();p.add_argument("--db",required=True);p.add_argument("--projects",required=True);p.add_argument("command",choices=["capabilities","submit","approve","claim","sent","ack","complete","uncertain","status","verify"]);p.add_argument("--json",default="{}");a=p.parse_args()
 x=json.loads(a.json);b=Broker(a.db,a.projects.split(","))
 try:
  methods={"capabilities":lambda:CAPABILITIES,"submit":b.submit,"approve":b.approve,"claim":b.claim,"sent":b.sent,"ack":b.acknowledge,"complete":b.complete,"uncertain":b.uncertain,"status":b.status,"verify":b.verify}
  r=methods[a.command](x) if a.command=="submit" else methods[a.command](**x)
  print(json.dumps(r,indent=2))
 finally:b.close()
if __name__=="__main__":main()
