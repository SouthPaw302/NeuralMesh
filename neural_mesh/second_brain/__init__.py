"""Owner-side Second Brain storage. Private databases are never Git artifacts."""
from __future__ import annotations
import argparse, contextlib, hashlib, json, os, re, sqlite3, tempfile
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

SCHEMA = Path(__file__).with_name("schema.sql")
TABLES = ("projects", "sources", "knowledge", "capabilities", "relationships",
          "evidence", "memories", "vectors", "learning_checkpoints", "pending_ingestion")
MAX_BYTES = 64 * 1024 * 1024

@contextlib.contextmanager
def connect(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        if db.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise ValueError("Unsupported Second Brain schema")
        yield db
    finally:
        db.close()

def check(path):
    with connect(path) as db:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity failed")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Broken source relationships")
        return {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in TABLES}

def initialize(path):
    p = Path(path)
    if p.exists():
        raise FileExistsError("Refusing to overwrite an existing brain")
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        with contextlib.closing(sqlite3.connect(p)) as db:
            db.executescript(SCHEMA.read_text(encoding="utf8"))
            db.commit()
        return check(p)
    except Exception:
        p.unlink(missing_ok=True)
        raise

def search(path, query, project=None, limit=10):
    """Bounded owner-side retrieval. Untrusted text cannot inject SQL/FTS syntax."""
    if not isinstance(query, str) or not 1 <= len(query) <= 500:
        raise ValueError("Invalid query")
    if not isinstance(limit, int) or not 1 <= limit <= 25:
        raise ValueError("Invalid result limit")
    tokens = re.findall(r"[^\W_]+", query.casefold(), re.UNICODE)[:16]
    if not tokens:
        return []
    expr = " OR ".join('"' + t + '"' for t in tokens)
    with connect(path) as db:
        rows = db.execute("""
          SELECT k.id,k.project_id,k.kind,k.title,k.body,k.confidence,
                 s.locator,s.revision,s.scope,bm25(knowledge_search) AS rank
          FROM knowledge_search JOIN knowledge k ON k.rowid=knowledge_search.rowid
          JOIN sources s ON s.id=k.source_id
          WHERE knowledge_search MATCH ? AND (? IS NULL OR k.project_id=?)
          ORDER BY rank,k.id LIMIT ?
        """, (expr, project, project, limit)).fetchall()
        return [dict(row) for row in rows]

def restore(destination, *, file_id, token, opener=urlopen):
    """Read one explicitly authorized existing Drive snapshot; never list Drive."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{15,128}", file_id or "") or not token:
        raise ValueError("Drive file ID and authorization required")
    p = Path(destination)
    p.parent.mkdir(parents=True, exist_ok=True)
    base = "https://www.googleapis.com/drive/v3/files/" + quote(file_id, safe="")
    headers = {"Authorization": "Bearer " + token}
    with opener(Request(base + "?fields=id,size,md5Checksum,trashed", headers=headers), timeout=30) as response:
        meta = json.loads(response.read(65536))
    size = int(meta.get("size", 0))
    if meta.get("id") != file_id or meta.get("trashed") or not 100 <= size <= MAX_BYTES:
        raise ValueError("Invalid Drive snapshot metadata")
    fd, tmp = tempfile.mkstemp(prefix=".brain-", suffix=".sqlite3", dir=p.parent)
    try:
        digest = hashlib.md5(usedforsecurity=False)
        total = 0
        with os.fdopen(fd, "wb") as out, opener(Request(base+"?alt=media", headers=headers), timeout=60) as response:
            while True:
                block = response.read(65536)
                if not block: break
                total += len(block)
                if total > size or total > MAX_BYTES:
                    raise ValueError("Snapshot exceeds declared size")
                digest.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        if total != size or (meta.get("md5Checksum") and digest.hexdigest() != meta["md5Checksum"]):
            raise ValueError("Snapshot size or checksum mismatch")
        summary = check(tmp)
        os.replace(tmp, p)
        return summary
    finally:
        Path(tmp).unlink(missing_ok=True)

def authorized_restore(destination):
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request as GoogleRequest
    secret = os.environ.get("NEURALMESH_DRIVE_SA_JSON")
    file_id = os.environ.get("NEURALMESH_BRAIN_FILE_ID")
    if not secret or not file_id:
        raise ValueError("Second Brain runtime authorization not configured")
    credentials = service_account.Credentials.from_service_account_info(
        json.loads(secret), scopes=["https://www.googleapis.com/auth/drive.readonly"])
    credentials.refresh(GoogleRequest())
    return restore(destination, file_id=file_id, token=credentials.token)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", required=True)
    p.add_argument("action", choices=["init", "check", "search", "restore"])
    p.add_argument("--query")
    p.add_argument("--project")
    p.add_argument("--limit", type=int, default=10)
    a = p.parse_args()
    try:
        if a.action == "init": result = initialize(a.db)
        elif a.action == "check": result = check(a.db)
        elif a.action == "restore": result = authorized_restore(a.db)
        else:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                raise ValueError("Private search output prohibited in hosted CI logs")
            result = search(a.db, a.query, a.project, a.limit)
        print(json.dumps(result, ensure_ascii=False))
    except Exception:
        # No private records, credentials, response body, or secret-bearing exceptions in logs.
        raise SystemExit("Second Brain operation failed; check schema, file ID and authorization.") from None

