"""Persist bounded reflection metadata and versioned adaptive connection checkpoints."""
import contextlib,json,math,re
from . import connect
from .maintenance import writer,now
EDGE=re.compile(r'^(?:comparison|diagnosis|planning|creative|evidence|explanation):(?:generation|coding|reasoning|math):(?:0[0-9]|1[0-9])<-(?:generation|coding|reasoning|math):(?:0[0-9]|1[0-9])$')
def validate_reflection(x):
    keys={'version','independent','assisted','quality','groups'}
    if not isinstance(x,dict):raise ValueError("Invalid reflection")
    legacy=x.get('version')==1 and set(x)==keys
    current=x.get('version')==2 and set(x)==keys|{'verifiedOutcome'} and (x['verifiedOutcome'] is None or type(x['verifiedOutcome']) is bool)
    if not (legacy or current) or x['independent'] not in ('pass','fail','unavailable') or x['assisted'] not in ('pass','fail','unavailable') or x['quality'] not in ('accepted','rejected') or not isinstance(x['groups'],list) or len(x['groups'])>20:raise ValueError("Invalid reflection")
    if current and ((x['verifiedOutcome'] is True and x['quality']!='accepted') or (x['verifiedOutcome'] is not True and x['groups'])):raise ValueError("Unverified reflection labels")
    seen=set()
    for group in x['groups']:
        if not isinstance(group,list) or not 2<=len(group)<=4:raise ValueError("Invalid group")
        hits=[]
        for c in group:
            if not isinstance(c,dict) or set(c)!={'edge','hit','strength'} or not isinstance(c['edge'],str) or not EDGE.fullmatch(c['edge']) or c['edge'] in seen or type(c['hit']) is not bool or type(c['strength']) not in (int,float) or not math.isfinite(c['strength']) or not 0<=c['strength']<=1:raise ValueError("Invalid label")
            seen.add(c['edge']);hits.append(c['hit'])
        if not any(hits) or all(hits):raise ValueError("No discriminating labels")
    return x
def schema(db):
    db.execute("CREATE TABLE IF NOT EXISTS mesh_reflections(request_id TEXT PRIMARY KEY REFERENCES experience_receipts(request_id),payload TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS mesh_plasticity(id TEXT PRIMARY KEY,parent TEXT,payload TEXT NOT NULL,created_at TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS mesh_plasticity_active(singleton INTEGER PRIMARY KEY CHECK(singleton=1),id TEXT NOT NULL REFERENCES mesh_plasticity(id))")
def record(db,x):
    schema(db);db.execute("INSERT OR IGNORE INTO mesh_reflections VALUES(?,?)",(x['id'],json.dumps(validate_reflection(x['reflection']),separators=(',',':'))))
def active(path):
    with connect(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='mesh_plasticity_active'").fetchone():return None
        r=db.execute("SELECT p.payload FROM mesh_plasticity p JOIN mesh_plasticity_active a ON a.id=p.id WHERE a.singleton=1").fetchone()
        return json.loads(r[0]) if r else None
def pending(path):
    cp=active(path);used=set(cp['payload']['evaluated']) if cp else set()
    with connect(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='mesh_reflections'").fetchone():return []
        out=[]
        for r in db.execute("SELECT r.request_id,r.payload FROM mesh_reflections r JOIN experience_receipts e ON e.request_id=r.request_id WHERE e.status='completed' ORDER BY e.recorded_at,r.request_id"):
            if r[0] in used:continue
            x=validate_reflection(json.loads(r[1]))
            if x.get('verifiedOutcome') is True and x['groups']:out.append({'id':r[0],'reflection':x})
            if len(out)>=50:break
        return out
def promote(path,w):
    # Existing single writer only; exact previous checkpoint comparison, historical versions retained.
    p=w['payload'];digest=w['sha256']
    if not re.fullmatch(r'[a-f0-9]{64}',digest) or p['version']!=1 or not isinstance(p['stats'],dict) or len(p['stats'])>10000 or len(p['evaluated'])>2000:raise ValueError("Invalid checkpoint")
    for k,v in p['stats'].items():
        if not EDGE.fullmatch(k) or type(v['wins']) is not int or type(v['trials']) is not int or not 0<=v['wins']<=v['trials']<=2000:raise ValueError("Invalid weights")
    with contextlib.closing(writer(path)) as db,db:
        schema(db);old=db.execute("SELECT id FROM mesh_plasticity_active WHERE singleton=1").fetchone()
        if old and old[0]!=p['parent']:raise ValueError("Checkpoint conflict")
        db.execute("INSERT OR IGNORE INTO mesh_plasticity VALUES(?,?,?,?)",(digest,p['parent'],json.dumps(w,separators=(',',':')),now()))
        db.execute("INSERT OR REPLACE INTO mesh_plasticity_active VALUES(1,?)",(digest,))
    return True
