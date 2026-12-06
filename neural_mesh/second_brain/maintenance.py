"""Private, bounded Second Brain maintenance. One authorized writer, no public content logs."""
import contextlib, hashlib, json, math, os, re, sqlite3, struct, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from . import check, connect, MAX_BYTES
ROOT=Path(__file__).resolve().parents[2]
MODEL="Xenova/all-MiniLM-L6-v2@751bff37182d3f1213fa05d7196b954e230abad9"
def now(): return datetime.now(timezone.utc).isoformat()
def ident(*parts): return hashlib.sha256("\0".join(parts).encode()).hexdigest()
def filehash(path): return hashlib.md5(Path(path).read_bytes(),usedforsecurity=False).hexdigest()
def writer(path):
    db=sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    return db
def project(db):
    p=db.execute("SELECT id FROM projects WHERE lower(name) IN ('neuralmesh','southpaw302/neuralmesh')").fetchone()
    if p is None: raise ValueError("NeuralMesh project missing")
    return p[0]
def source(db,p,title,locator,revision,kind="git",scope="public"):
    i=ident(p,locator,revision or "")
    db.execute("INSERT OR IGNORE INTO sources VALUES(?,?,?,?,?,?,?,?)",(i,p,title,kind,locator,revision,scope,now()))
    return i
def knowledge(db,p,s,kind,title,body,confidence):
    i=ident(p,s,kind,title,body)
    db.execute("INSERT OR IGNORE INTO knowledge VALUES(?,?,?,?,?,?,?,?,NULL)",(i,p,s,kind,title,body,confidence,now()))
    return i
def relation(db,a,b,kind,qualification):
    if a!=b: db.execute("INSERT OR IGNORE INTO relationships VALUES(?,?,?,?,?)",(ident(a,b,kind),a,b,kind,qualification))
def memory(db,p,i,kind,content,ref,consent):
    existing=db.execute("SELECT kind,content,source_ref,consent FROM memories WHERE id=?",(i,)).fetchone()
    if existing and tuple(existing)!=(kind,content,ref,consent): raise ValueError("Conflicting memory identity")
    db.execute("INSERT OR IGNORE INTO memories VALUES(?,?,?,?,?,?,?,?,NULL)",(i,p,"private" if consent=="explicit" else "public",kind,content,ref,consent,now()))
def seed(path,root=ROOT):
    sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    base="https://github.com/SouthPaw302/NeuralMesh/blob/"+sha+"/"
    with contextlib.closing(writer(path)) as db, db:
        p=project(db)
        db.execute("UPDATE projects SET head_sha=?,reviewed_at=?,status='self-knowledge-reviewed' WHERE id=?",(sha,now(),p))
        stages={}
        old=db.execute("SELECT value FROM metadata WHERE key='self_source_revision'").fetchone()
        previous=old[0] if old else None
        def pinned(title,rel):
            raw=(root/rel).read_bytes(); digest=hashlib.sha256(raw).hexdigest()
            key="self-file:"+rel
            row=db.execute("SELECT value FROM metadata WHERE key=?",(key,)).fetchone()
            if row:
                m=json.loads(row[0])
                if m["digest"]==digest and db.execute("SELECT 1 FROM sources WHERE id=?",(m["source"],)).fetchone(): return m["source"]
            revision=sha
            if previous and not row:
                # Adopt the first ingestion's existing pinned reference when bytes are unchanged.
                try:
                    prior=subprocess.check_output(["git","show",previous+":"+rel],cwd=root,stderr=subprocess.DEVNULL)
                    oldid=ident(p,"https://github.com/SouthPaw302/NeuralMesh/blob/"+previous+"/"+rel,previous)
                    if prior==raw and db.execute("SELECT 1 FROM sources WHERE id=?",(oldid,)).fetchone(): revision=previous
                except subprocess.CalledProcessError: pass
            sid=source(db,p,title,"https://github.com/SouthPaw302/NeuralMesh/blob/"+revision+"/"+rel,revision)
            db.execute("INSERT OR REPLACE INTO metadata VALUES(?,?)",(key,json.dumps({"digest":digest,"source":sid})))
            return sid
        for f in sorted((root/"docs").glob("*.md"))+[root/"README.md"]:
            rel=str(f.relative_to(root)); data=f.read_text(encoding="utf8")
            title=next((x.lstrip("# ").strip() for x in data.splitlines() if x.startswith("# ")),f.stem)
            s=pinned(title,rel)
            # Bound excerpts, retain original source and separate reported results.
            head=data.split("## Verified results",1)[0][:1800]
            kid=knowledge(db,p,s,"architecture",title,head,"documented")
            m=re.match(r"STAGE(\d+)",f.stem)
            if m: stages[int(m.group(1))]=kid
            if "## Verified results" in data:
                result=data.split("## Verified results",1)[1][:2300]
                eid=knowledge(db,p,s,"experiment",title+" — reported results",result,"documented")
                relation(db,kid,eid,"evaluated-by","Documented acceptance results; underlying run references retained")
                memory(db,p,ident("experiment",s), "episodic",result,s,"imported-approved")
                db.execute("INSERT OR IGNORE INTO evidence VALUES(?,?,?,?,?,?,?)",(ident(s,"reported"),s,p,"reported-experiment",result[:700],"documented source; not rerun in Stage 23",now()))
        for a,b in zip(sorted(stages),sorted(stages)[1:]): relation(db,stages[a],stages[b],"chronological-successor","Stage numbering; not causal proof")
        for rel in ["embedded/verified-model-lock.json","embedded/expanded-model-lock.json"]:
            models=json.loads((root/rel).read_text());s=pinned("Pinned model registry",rel)
            for role,m in models.items():
                title=m["repo"]+" — "+role
                body=json.dumps({k:m[k] for k in ("repo","task","dtype","revision")},sort_keys=True)
                k=knowledge(db,p,s,"model",title,body,"source-present")
                db.execute("INSERT OR IGNORE INTO capabilities VALUES(?,?,?,?,?,?,?)",(ident("model",role,s),p,s,title,role,"Pinned model; runtime validation in stage receipts","Invoke only through bounded NeuralMesh runtime"))
                if 6 in stages: relation(db,stages[6],k,"model-capability","Model registry source")
        for name,rel,entry,stage in [
          ("Distributed research","embedded/distributed-reasoning.mjs","execute / aggregate",13),
          ("Adaptive routing","embedded/continuous-learning.mjs","verify / update / classify",16),
          ("Experiential memory","embedded/experiential-memory.mjs","validate / rank / append",9),
          ("Second Brain search","neural_mesh/second_brain/__init__.py","search",23),
          ("Private semantic retrieval","embedded/brain-lookup.mjs","lookup",23),
          ("Cloud chat","embedded/cloud-chat.mjs","authenticated research envelope",21)]:
            if not (root/rel).is_file(): raise ValueError("Missing capability source")
            s=pinned(name,rel)
            k=knowledge(db,p,s,"procedure",name,entry+" — descriptive reference; not execution permission","source-present")
            db.execute("INSERT OR IGNORE INTO capabilities VALUES(?,?,?,?,?,?,?)",(ident("cap",s),p,s,name,entry,"Source present","Existing bounded interface only"))
            memory(db,p,ident("procedure",s),"procedural",name+": "+entry,s,"imported-approved")
            if stage in stages: relation(db,stages[stage],k,"documents-capability","Pinned executable source")
        rel="embedded/memory/snapshot-v2.json"; snap=json.loads((root/rel).read_text());s=pinned("Stage 9 persisted experiences",rel)
        for record in snap["records"]:
            c=record["content"]; body=json.dumps({k:v for k,v in c.items() if k not in ("vector","native","output","packet","query_vector")},ensure_ascii=False)[:1800]
            memory(db,p,ident("stage9",c["id"]),"episodic",body,s,"imported-approved")
        # Canonical Stage 16 checkpoint is independently replayed in Node before storing.
        db.execute("CREATE TABLE IF NOT EXISTS checkpoint_payloads(id TEXT PRIMARY KEY,payload TEXT NOT NULL CHECK(json_valid(payload)))")
        db.execute("INSERT OR REPLACE INTO metadata VALUES('self_source_revision',?)",(sha,))
        db.execute("INSERT OR IGNORE INTO audit_events VALUES(?,?,?,?)",(ident("self-seed",sha),"self-ingestion","Versioned NeuralMesh documentation, models, capabilities and recorded experience",now()))
    return check(path)
def rows_for_embedding(path):
    with connect(path) as db:
        return [dict(r) for r in db.execute("SELECT k.id,k.title,k.body FROM knowledge k LEFT JOIN vectors v ON v.record_id=k.id AND v.model_id=? WHERE v.record_id IS NULL ORDER BY k.id LIMIT 513",(MODEL,))]
def store_vectors(path,rows):
    if not isinstance(rows,list) or len(rows)>512: raise ValueError("Invalid batch")
    with contextlib.closing(writer(path)) as db, db:
        for r in rows:
            v=r["vector"]
            if len(v)!=384 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in v) or abs(sum(x*x for x in v)-1)>0.01: raise ValueError("Invalid normalized vector")
            db.execute("INSERT OR IGNORE INTO vectors VALUES(?,?,?,?,?)",(r["id"],MODEL,384,struct.pack("<384f",*v),now()))
def get_checkpoint(path):
    with connect(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='checkpoint_payloads'").fetchone(): return None
        r=db.execute("SELECT payload FROM checkpoint_payloads WHERE id='active-router'").fetchone()
        return json.loads(r[0]) if r else None
def set_checkpoint(path,payload,metrics):
    with contextlib.closing(writer(path)) as db, db:
        p=project(db); db.execute("CREATE TABLE IF NOT EXISTS checkpoint_payloads(id TEXT PRIMARY KEY,payload TEXT NOT NULL CHECK(json_valid(payload)))")
        digest=payload["sha256"]; text=json.dumps(payload,separators=(",",":"))
        if len(text)>4_000_000: raise ValueError("Checkpoint bound")
        db.execute("INSERT OR REPLACE INTO checkpoint_payloads VALUES('active-router',?)",(text,))
        db.execute("INSERT OR IGNORE INTO learning_checkpoints VALUES(?,?,?,?,?,?,?,?)",(digest,None,"MiniLM router","private:active-router",digest,"accepted",json.dumps(metrics),now()))
def remember(path,rid,text,kind="semantic",proof=False):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",rid) or not 1<=len(text)<=1000 or kind not in ("semantic","episodic","procedural"): raise ValueError("Invalid memory")
    with contextlib.closing(writer(path)) as db, db:
        p=project(db); run=os.environ.get("GITHUB_RUN_ID","local")
        i=ident("owner-memory",rid)
        existing=db.execute("SELECT kind,content,source_ref,consent FROM memories WHERE id=?",(i,)).fetchone()
        if existing:
            if existing[0]!=kind or existing[1]!=text or existing[3]!=("imported-approved" if proof else "explicit"): raise ValueError("Conflicting memory identity")
            k=db.execute("SELECT id FROM knowledge WHERE source_id=? AND body=? AND kind=?",(existing[2],text,"memory-"+kind)).fetchone()
            if not k: raise ValueError("Missing linked knowledge")
            return k[0]
        loc="https://github.com/SouthPaw302/NeuralMesh/actions/runs/"+run
        s=source(db,p,"Private owner memory receipt",loc,rid,"workflow","private")
        i=ident("owner-memory",rid)
        memory(db,p,i,kind,text,s,"imported-approved" if proof else "explicit")
        k=knowledge(db,p,s,"memory-"+kind,"Stage 23 restoration proof" if proof else "Owner-supplied "+kind+" memory",text,"documented" if proof else "unverified")
        return k
def graph(path):
    with connect(path) as db:
        p=project(db)
        ids=[r[0] for r in db.execute("SELECT id FROM knowledge WHERE project_id=? AND kind IN ('architecture','model','procedure') ORDER BY CASE kind WHEN 'model' THEN 0 WHEN 'procedure' THEN 1 ELSE 2 END,title LIMIT 65",(p,))]
        ids += [r[0] for r in db.execute("""SELECT k.id FROM knowledge k JOIN sources s ON s.id=k.source_id
            WHERE k.project_id=? AND k.kind='wiki-page' AND k.confidence='manual-review' AND s.scope='public'
            AND NOT EXISTS(SELECT 1 FROM knowledge newer WHERE newer.supersedes=k.id)
            ORDER BY k.title,k.id LIMIT 35""",(p,))]
        nodes=[dict(r) for r in db.execute("SELECT id,title,kind FROM knowledge WHERE id IN ("+",".join("?"*len(ids))+")",ids)] if ids else []
        allowed=set(ids)
        edges=[dict(r) for r in db.execute("SELECT left_id AS a,right_id AS b,relation FROM relationships") if r[0] in allowed and r[1] in allowed]
        return {"nodes":nodes,"edges":edges,"coverage":"bounded self-knowledge and current wiki subgraph"}
def publish(path,expected):
    # Existing user-owned file only. Single GitHub writer group; compare pre-write checksum.
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    fid=os.environ["NEURALMESH_BRAIN_FILE_ID"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{15,128}",fid): raise ValueError("Invalid file id")
    auth=service_account.Credentials.from_service_account_info(json.loads(os.environ["NEURALMESH_DRIVE_SA_JSON"]),scopes=["https://www.googleapis.com/auth/drive"])
    base="https://www.googleapis.com/drive/v3/files/"+fid
    with AuthorizedSession(auth) as session:
        meta=session.get(base,params={"fields":"id,md5Checksum,size,trashed,version,capabilities(canEdit)"},timeout=30);meta.raise_for_status();m=meta.json()
        if m.get("id")!=fid or m.get("trashed") or not m.get("capabilities",{}).get("canEdit") or m.get("md5Checksum")!=expected: raise ValueError("Write permission or concurrent revision conflict")
        check(path); raw=Path(path).read_bytes()
        if len(raw)>MAX_BYTES: raise ValueError("Database too large")
        headers={"Content-Type":"application/octet-stream"}
        if meta.headers.get("ETag"): headers["If-Match"]=meta.headers["ETag"]
        res=session.patch("https://www.googleapis.com/upload/drive/v3/files/"+fid,params={"uploadType":"media","fields":"id,md5Checksum,size,version"},headers=headers,data=raw,timeout=120);res.raise_for_status()
        expected_new=hashlib.md5(raw,usedforsecurity=False).hexdigest()
        if res.json().get("md5Checksum")!=expected_new: raise ValueError("Publish checksum mismatch")
        read=session.get(base,params={"fields":"md5Checksum,size"},timeout=30);read.raise_for_status()
        if read.json().get("md5Checksum")!=expected_new: raise ValueError("Readback checksum mismatch")
    return True
def main():
    action,path=sys.argv[1:3]
    try:
        if action=="seed": seed(path); print("SELF_KNOWLEDGE_SEEDED=true")
        elif action=="publish": publish(path,sys.argv[3]);print("DRIVE_WRITE_VERIFIED=true")
        elif action=="hash": print(filehash(path))
        elif action=="proof":
            with connect(path) as db:
                p=project(db); c=check(path)
                assert c["vectors"]==c["knowledge"] and c["vectors"]>0
                assert db.execute("SELECT 1 FROM memories WHERE id=?",(ident("owner-memory","stage23-durable-proof"),)).fetchone()
                assert db.execute("SELECT count(*) FROM memories WHERE project_id=?",(p,)).fetchone()[0]>=50
                assert c["relationships"]>7 and c["capabilities"]>10 and get_checkpoint(path)
                assert graph(path)["edges"]
            print("FRESH_RESTORE=true SELF_KNOWLEDGE=true DURABLE_MEMORY=true PERSISTED_VECTORS=true GRAPH=true CAPABILITIES=true CHECKPOINT=true")
        else:
            # IPC exclusively: caller captures stdout; never invoke these actions as direct Actions steps.
            q=json.loads(sys.stdin.read(8_000_000))
            if action=="rows": out=rows_for_embedding(path)
            elif action=="vectors": store_vectors(path,q);out=True
            elif action=="checkpoint": out=get_checkpoint(path)
            elif action=="set-checkpoint": set_checkpoint(path,q["payload"],q["metrics"]);out=True
            elif action=="remember": out=remember(path,**q)
            elif action=="correct-episode":
                from .experience import correct_episode
                out=correct_episode(path,**q)
            elif action=="graph": out=graph(path)
            elif action in ("wiki-history","wiki-exact","wiki-rows"):
                from .wiki import historical, current_exact, missing_vectors
                out=historical(path,q["query"]) if action=="wiki-history" else current_exact(path,q["query"]) if action=="wiki-exact" else missing_vectors(path)
            elif action in ("experience-ids","experience-append","experience-rows"):
                from .experience import known_artifacts,append_batch,missing_vectors
                out=known_artifacts(path) if action=="experience-ids" else append_batch(path,q) if action=="experience-append" else missing_vectors(path)
            elif action in ('plasticity-active','plasticity-pending','plasticity-promote'):
                from .plasticity import active,pending,promote
                out=active(path) if action=='plasticity-active' else pending(path) if action=='plasticity-pending' else promote(path,q)
            else: raise ValueError("Unknown action")
            print(json.dumps(out,ensure_ascii=False))
    except Exception as e:
        status=getattr(getattr(e,"response",None),"status_code",None)
        print("Second Brain operation failed"+(" HTTP "+str(status) if status in (400,401,403,404,409,412,429,500,503) else ""),file=sys.stderr)
        raise SystemExit(1) from None
if __name__=="__main__": main()
