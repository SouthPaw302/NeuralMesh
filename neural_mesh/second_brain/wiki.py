"""Bounded, reviewed repository wiki ingestion; never export private records."""
import contextlib
import hashlib
import json
import re
import subprocess
from pathlib import Path
from . import check, connect
from .maintenance import writer, project, source, knowledge, relation

ROOT = Path(__file__).resolve().parents[2]
KEY = "wiki-page:"
SLUG = re.compile(r"[a-z][a-z0-9-]{0,39}")
REV = re.compile(r"v[1-9][0-9]{0,3}")

def load_pages(root=ROOT):
    manifest = json.loads((root / "wiki/manifest.json").read_text())
    if manifest["schema"] != "neuralmesh-public-wiki-v1":
        raise ValueError("Invalid wiki manifest")
    rows = manifest["pages"]
    if not 10 <= len(rows) <= 60:
        raise ValueError("Wiki size")
    seen = set()
    active = {}
    for row in rows:
        slug, rev = row["slug"], row["revision"]
        if not SLUG.fullmatch(slug) or not REV.fullmatch(rev) or (slug, rev) in seen:
            raise ValueError("Invalid or duplicate page")
        if row["path"] != f"wiki/pages/{slug}-{rev}.md":
            raise ValueError("Invalid wiki path")
        if not re.fullmatch(r"https://github\.com/SouthPaw302/NeuralMesh/blob/[0-9a-f]{40}/[A-Za-z0-9_./-]+", row["source"]):
            raise ValueError("Invalid public source")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["reviewed"]):
            raise ValueError("Invalid review date")
        prev = row.get("supersedes")
        if prev is not None and (slug, prev) not in seen:
            raise ValueError("Superseded page must precede replacement")
        if prev is not None and active.get(slug) != prev:
            raise ValueError("Revision chain fork")
        if prev is None and slug in active:
            raise ValueError("Missing supersession")
        active[slug] = rev
        seen.add((slug, rev))
        raw = (root / row["path"]).read_bytes()
        body = raw.decode("utf-8")
        if not 50 <= len(body) <= 2300 or not body.startswith("# " + row["title"] + "\n"):
            raise ValueError("Wiki page bounds or heading")
        row["body"] = body
        row["digest"] = hashlib.sha256(raw).hexdigest()
    for row in rows:
        if row["current"] != (active[row["slug"]] == row["revision"]) or any(link not in active for link in row["links"]):
            raise ValueError("Bad current revision or link")
    return rows

def ingest(path, root=ROOT, commit=None):
    pages = load_pages(root)
    commit = commit or subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40}",commit):
        raise ValueError("Unpinned wiki source")
    with contextlib.closing(writer(path)) as db, db:
        p = project(db)
        ids = {}
        current = {}
        for row in pages:
            slug, rev = row["slug"], row["revision"]
            key = KEY + slug + "@" + rev
            old = db.execute("SELECT value FROM metadata WHERE key=?",(key,)).fetchone()
            signature = hashlib.sha256(json.dumps({k:row[k] for k in ("slug","revision","title","digest","source","reviewed","links")},sort_keys=True).encode()).hexdigest()
            if old:
                record = json.loads(old[0])
                if record["signature"] != signature or not db.execute("SELECT 1 FROM knowledge WHERE id=? AND project_id=?",(record["id"],p)).fetchone():
                    raise ValueError("Wiki revision changed or unavailable")
                kid = record["id"]
            else:
                locator = "https://github.com/SouthPaw302/NeuralMesh/blob/" + commit + "/" + row["path"]
                sid = source(db,p,row["title"],locator,rev+"-"+row["digest"],scope="public")
                db.execute("UPDATE sources SET reviewed_at=? WHERE id=?",(row["reviewed"],sid))
                kid = knowledge(db,p,sid,"wiki-page",row["title"],row["body"],"manual-review")
                if row.get("supersedes"):
                    db.execute("UPDATE knowledge SET supersedes=? WHERE id=?",(ids[(slug,row["supersedes"])],kid))
                db.execute("INSERT INTO metadata VALUES(?,?)",(key,json.dumps({"id":kid,"signature":signature,"slug":slug,"revision":rev,"reviewed":row["reviewed"],"source":row["source"]})))
            ids[(slug,rev)] = kid
            if row["current"]:
                current[slug] = kid
        for row in pages:
            if row["current"]:
                for target in row["links"]:
                    relation(db,current[row["slug"]],current[target],"wiki-link","Reviewed Markdown page association")
        for slug,kid in current.items():
            if db.execute("SELECT 1 FROM knowledge WHERE supersedes=?",(kid,)).fetchone():
                raise ValueError("Wiki checkout is older than persisted revisions")
        db.execute("INSERT OR IGNORE INTO audit_events VALUES(?,?,?,?)",("wiki-"+commit,"wiki-ingestion","Reviewed public wiki revisions indexed",pages[0]["reviewed"]))
    check(path)
    return len(current)

def historical(path, query):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}@v[1-9][0-9]{0,3}",query):
        return None
    with connect(path) as db:
        row = db.execute("SELECT value FROM metadata WHERE key=?",(KEY+query,)).fetchone()
        if not row:
            return None
        meta = json.loads(row[0])
        item = db.execute("""SELECT k.id,k.title,k.body,k.confidence,s.locator,s.revision
            FROM knowledge k JOIN sources s ON s.id=k.source_id
            WHERE k.id=? AND k.project_id=? AND k.kind='wiki-page' AND s.scope='public'""",(meta["id"],project(db))).fetchone()
        return {**dict(item),"reviewed":meta["reviewed"],"source":meta["source"],"category":"wiki"} if item else None

def current_exact(path, slug):
    if not SLUG.fullmatch(slug):
        return None
    with connect(path) as db:
        rows = db.execute("""SELECT m.key FROM metadata m JOIN knowledge k ON k.id=json_extract(CASE WHEN json_valid(m.value) THEN m.value ELSE '{}' END,'$.id')
            JOIN sources s ON k.source_id=s.id
            WHERE m.key LIKE ? AND k.project_id=? AND k.kind='wiki-page' AND s.scope='public'
            AND NOT EXISTS (SELECT 1 FROM knowledge newer WHERE newer.supersedes=k.id)""",(KEY+slug+"@%",project(db))).fetchall()
        if len(rows)!=1:
            return None
        return historical(path,rows[0]["key"][len(KEY):])

def missing_vectors(path):
    from .maintenance import MODEL
    with connect(path) as db:
        return [dict(r) for r in db.execute("""SELECT k.id,k.title,k.body FROM knowledge k LEFT JOIN vectors v ON v.record_id=k.id AND v.model_id=?
            WHERE k.project_id=? AND k.kind='wiki-page' AND v.record_id IS NULL ORDER BY k.id LIMIT 61""",(MODEL,project(db)))]

def verify(path):
    pages = load_pages()
    with connect(path) as db:
        for row in pages:
            key = row["slug"]+"@"+row["revision"]
            item = historical(path,key)
            if not item or item["body"] != row["body"]:
                raise ValueError("Wiki revision not restored")
            current = not bool(db.execute("SELECT 1 FROM knowledge WHERE supersedes=?",(item["id"],)).fetchone())
            if current != row["current"]:
                raise ValueError("Wiki revision eligibility mismatch")
        if missing_vectors(path):
            raise ValueError("Wiki embeddings missing")
    return len(pages)

if __name__ == "__main__":
    import sys
    try:
        action,path = sys.argv[1:3]
        result = ingest(path) if action=="ingest" else verify(path) if action=="verify" else None
        if result is None:
            raise ValueError("Invalid wiki operation")
        print("WIKI_"+action.upper()+"="+str(result))
    except Exception:
        raise SystemExit("Wiki operation failed; private state was not printed") from None
