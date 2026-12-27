"""Nexus Keet bridge: authenticated, one-operation worker envelope. Stdlib only."""
import hashlib,hmac,json,os,re,sqlite3,time,uuid
from pathlib import Path
SCHEMA="NEXUS/KEET-BRIDGE/1"
OP="peer_fixture"
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def digest(x):return hashlib.sha256(canon(x)).hexdigest()
def mac(key,x):return hmac.new(key,canon(x),hashlib.sha256).hexdigest()
def key_from_env():
    k=bytes.fromhex(os.environ["NEXUS_BRIDGE_KEY"])
    if len(k)!=32:raise ValueError("key length")
    return k
def request(key,fixture_hash,now=None):
    now=int(time.time()) if now is None else now
    body={"schema":SCHEMA,"id":uuid.uuid4().hex,"op":OP,"scope":"synthetic-only","created":now,"expires":now+600,"fixture_sha256":fixture_hash}
    return {"body":body,"mac":mac(key,body)}
def validate_request(envelope,key,fixture_hash,now=None):
    if set(envelope)!={"body","mac"}:raise ValueError("envelope")
    b=envelope["body"]
    if not isinstance(b,dict) or set(b)!={"schema","id","op","scope","created","expires","fixture_sha256"}:raise ValueError("request shape")
    if not isinstance(envelope["mac"],str) or not hmac.compare_digest(mac(key,b),envelope["mac"]):raise ValueError("invalid signature")
    if b["schema"]!=SCHEMA or b["op"]!=OP or b["scope"]!="synthetic-only" or not re.fullmatch("[0-9a-f]{32}",b["id"]):raise ValueError("operation not permitted")
    if not re.fullmatch("[0-9a-f]{64}",fixture_hash) or b["fixture_sha256"]!=fixture_hash:raise ValueError("fixture mismatch")
    now=int(time.time()) if now is None else now
    if type(b["created"]) is not int or type(b["expires"]) is not int or not 0<b["expires"]-b["created"]<=600 or b["created"]>now+30 or b["expires"]<now:raise ValueError("expired or invalid time")
    return b
def receipt(req,key,status,result):
    if status not in {"passed","failed","indeterminate"}:raise ValueError("status")
    b={"schema":SCHEMA,"id":req["body"]["id"],"request_sha256":digest(req),"status":status,"result":result,"actual_keet_message_delivered":False}
    return {"body":b,"mac":mac(key,b)}
def verify_receipt(req,r,key):
    if set(r)!={"body","mac"}:raise ValueError("receipt envelope")
    b=r["body"]
    if set(b)!={"schema","id","request_sha256","status","result","actual_keet_message_delivered"}:raise ValueError("receipt shape")
    if not hmac.compare_digest(mac(key,b),r["mac"]):raise ValueError("receipt signature")
    if b["schema"]!=SCHEMA or b["id"]!=req["body"]["id"] or b["request_sha256"]!=digest(req) or b["status"] not in {"passed","failed","indeterminate"} or b["actual_keet_message_delivered"] is not False:raise ValueError("receipt binding")
    return b
def claim(db,req):
    id=req["body"]["id"]; tag=digest(req)
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY,hash TEXT NOT NULL,receipt TEXT)")
        c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT hash,receipt FROM requests WHERE id=?",(id,)).fetchone()
        if old:
            if old[0]!=tag:raise ValueError("request id conflict")
            return False,json.loads(old[1]) if old[1] else None
        c.execute("INSERT INTO requests VALUES(?,?,NULL)",(id,tag))
        return True,None
def finish(db,req,r):
    with sqlite3.connect(db) as c:
        n=c.execute("UPDATE requests SET receipt=? WHERE id=? AND hash=? AND receipt IS NULL",(canon(r).decode(),req["body"]["id"],digest(req))).rowcount
        if n!=1:raise ValueError("journal conflict")
def fixture_hash(root):
    root=Path(root)
    files=["native-proof.cjs","package.json","package-lock.json"]
    return digest({n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files})
