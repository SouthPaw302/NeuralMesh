"""Idempotent owner-authorized episodic journal. Reuse existing transactional schema."""
import contextlib, hashlib, json, re
from datetime import datetime, timezone
from . import connect
from .maintenance import writer, project, ident, source, knowledge, memory, MODEL, now
UUID=re.compile(r'^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$')
SECRET=re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:gh[pousr]_[A-Za-z0-9_]{16,}|github_pat_[A-Za-z0-9_]{16,}|sk-(?:proj-)?[A-Za-z0-9_-]{16,}|AIza[A-Za-z0-9_-]{30,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{12,})\b|(?:authorization\s*:\s*bearer|bearer\s+[A-Za-z0-9._~+/-]{16,}|(?:password|passwd|secret|api[_ -]?key|access[_ -]?token|private[_ -]?key|client[_ -]?secret|session[_ -]?cookie)\s*(?:=|:)\s*\S+)|\b(?:[a-f0-9]{48,}|[A-Za-z0-9_-]{80,})\b',re.I)
ROLES=set('arithmetic local-greeting generation translation sentiment entities math coding reasoning embedding knowledge identity memory-write memory-read unverified-event logic auto'.split())
def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS experience_receipts(
        request_id TEXT PRIMARY KEY, digest TEXT NOT NULL, knowledge_id TEXT NOT NULL REFERENCES knowledge(id),
        origin TEXT NOT NULL, status TEXT NOT NULL, recorded_at TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS experience_artifacts(
        artifact_id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES experience_receipts(request_id))""")
def validate(x):
    if not isinstance(x,dict) or set(x) not in ({'schema','id','occurredAt','origin','role','status','question','answer'},{'schema','id','occurredAt','origin','role','status','question','answer','reflection'}) or x['schema']!='neuralmesh-experience-v1':raise ValueError("Invalid schema")
    if not isinstance(x['id'],str) or not UUID.fullmatch(x['id']) or type(x['occurredAt']) is not int or not 946684800000<=x['occurredAt']<=int(datetime.now(timezone.utc).timestamp()*1000)+86400000:raise ValueError("Invalid identity")
    if x['origin'] not in ('browser','runner','mesh') or x['role'] not in ROLES or x['status'] not in ('completed','rejected','error','redacted'):raise ValueError("Invalid provenance")
    if not isinstance(x['question'],str) or not x['question'].strip() or len(x['question'])>2000 or not isinstance(x['answer'],str) or len(x['answer'])>5000:raise ValueError("Invalid text")
    if SECRET.search(x['question']) or SECRET.search(x['answer']):raise ValueError("Recognized credential material")
    if x['status']=='redacted' and (x['question']!='[Credential-like material omitted]' or x['answer']!=x['question']):raise ValueError("Invalid redaction")
    if 'reflection' in x:
        if x['origin']!='mesh':raise ValueError('Invalid reflection origin')
        from .plasticity import validate_reflection
        validate_reflection(x['reflection'])
    return x
def known_artifacts(path):
    with connect(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='experience_artifacts'").fetchone():return []
        return [r[0] for r in db.execute("SELECT artifact_id FROM experience_artifacts ORDER BY artifact_id")]
def append_batch(path,items):
    if not isinstance(items,list) or len(items)>100:raise ValueError("Invalid batch")
    result={'inserted':0,'duplicate':0,'rejected':0,'receipts':0}
    with contextlib.closing(writer(path)) as db, db:
        schema(db);p=project(db)
        for item in items:
            db.execute("SAVEPOINT journal_item")
            try:
                if set(item)!={'artifact','experience'} or not isinstance(item['artifact'],str) or not re.fullmatch(r'\d{1,25}',item['artifact']):raise ValueError("Invalid artifact")
                x=validate(item['experience']);artifact=item['artifact'];rid=x['id']
                digest=hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
                prior=db.execute("SELECT digest FROM experience_receipts WHERE request_id=?",(rid,)).fetchone()
                seen=db.execute("SELECT request_id FROM experience_artifacts WHERE artifact_id=?",(artifact,)).fetchone()
                if prior and prior[0]!=digest or seen and seen[0]!=rid:raise ValueError("Conflicting journal identity")
                if not prior:
                    date=datetime.fromtimestamp(x['occurredAt']/1000,timezone.utc).isoformat()
                    s=source(db,p,'Private interaction journal','private:experience:'+rid,rid,'workflow','private')
                    body=f"Historical interaction ({date}; {x['origin']}; {x['role']}; {x['status']}). Model output is unverified, not an established fact.\nUser: {x['question']}\nNeuralMesh: {x['answer']}"
                    memory(db,p,ident('experience',rid),'episodic',body,s,'explicit')
                    kid=knowledge(db,p,s,'memory-episodic','Conversation experience — '+x['role'],body,'unverified')
                    db.execute("INSERT INTO experience_receipts VALUES(?,?,?,?,?,?)",(rid,digest,kid,x['origin'],x['status'],now()))
                if 'reflection' in x:
                    from .plasticity import record
                    record(db,x)
                db.execute("INSERT OR IGNORE INTO experience_artifacts VALUES(?,?)",(artifact,rid))
                db.execute("RELEASE journal_item")
                result['inserted']+=int(not prior);result['duplicate']+=int(bool(prior));result['receipts']+=int(not seen)
            except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
                db.execute("ROLLBACK TO journal_item");db.execute("RELEASE journal_item");result['rejected']+=1
    return result
def missing_vectors(path):
    with connect(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='experience_receipts'").fetchone():return []
        return [dict(r) for r in db.execute("""SELECT k.id,k.title,k.body FROM experience_receipts e
            JOIN knowledge k ON k.id=e.knowledge_id LEFT JOIN vectors v ON v.record_id=k.id AND v.model_id=?
             WHERE v.record_id IS NULL AND e.status='completed' ORDER BY e.recorded_at,e.request_id LIMIT 100""",(MODEL,))]


def correct_episode(path, *, rid, episode, text):
    """Record an explicit owner correction alongside its original archived receipt."""
    if not UUID.fullmatch(rid) or not UUID.fullmatch(episode) or not 1 <= len(text.strip()) <= 1000 or SECRET.search(text):
        raise ValueError("Invalid lesson")
    text = text.strip()
    rid, episode = rid.lower(), episode.lower()
    with contextlib.closing(writer(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        p = project(db)
        schema(db)
        original = db.execute("""
            SELECT k.id FROM experience_receipts e JOIN knowledge k ON k.id = e.knowledge_id
            WHERE lower(e.request_id) = ? AND k.project_id = ? AND e.status <> 'redacted'
        """, (episode, p)).fetchone()
        if not original:
            raise ValueError("Episode unavailable for correction")

        locator = "private:experience:" + episode
        prior = db.execute("""
            SELECT k.id, k.title, k.body, s.locator FROM knowledge k JOIN sources s ON k.source_id = s.id
            WHERE k.project_id = ? AND s.title = 'Private owner correction' AND s.revision = ? AND k.kind = 'lesson'
        """, (p, rid)).fetchone()
        if prior:
            if prior[2] != text or prior[3] != locator:
                raise ValueError("Conflicting correction identity")
            return {"id": prior[0], "title": prior[1], "body": prior[2]}

        previous = db.execute("""
            SELECT k.id FROM knowledge k JOIN sources s ON k.source_id = s.id
            WHERE k.project_id = ? AND k.kind = 'lesson' AND s.title = 'Private owner correction'
              AND s.locator = ? AND NOT EXISTS (SELECT 1 FROM knowledge newer WHERE newer.supersedes = k.id)
        """, (p, locator)).fetchone()
        title = "Owner-confirmed lesson"
        sid = source(db, p, "Private owner correction", locator, rid, "workflow", "private")
        kid = knowledge(db, p, sid, "lesson", title, text, "manual-review")
        db.execute("UPDATE knowledge SET supersedes = ? WHERE id = ?", ((previous or original)[0], kid))
        return {"id": kid, "title": title, "body": text}
