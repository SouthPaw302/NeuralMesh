"""Private, purpose-scoped retrieval for the chat runtime."""
import json
import math
import re
import struct
import sys

from . import connect
from .maintenance import MODEL, project

STOP = set("a an the what which who is are was were did do does we our i you me my about in on for to of and or with from please tell explain search knowledge find project projects second brain".split())
LIMIT = 25
VECTOR = struct.Struct("<384f")
SELF_SOURCE = "https://github.com/SouthPaw302/NeuralMesh/blob/"

# Resolve trust and source revision before either search selects its top hits.
ELIGIBLE = """
WITH superseded AS (
    SELECT DISTINCT supersedes AS id FROM knowledge
    WHERE project_id = :project AND supersedes IS NOT NULL
), catalog AS (
    SELECT k.rowid, k.id, k.project_id, k.kind, k.title, k.body,
           k.confidence, s.locator, s.revision, s.scope,
           CASE WHEN k.kind='wiki-page' THEN s.reviewed_at END AS reviewed,
           CASE
               WHEN k.kind = 'memory-episodic'
                    OR (s.source_type = 'workflow' AND s.title = 'Private interaction journal')
                   THEN 'history'
               WHEN k.kind = 'wiki-page' AND k.confidence = 'manual-review' AND s.scope = 'public'
                   THEN 'wiki'
               WHEN k.kind = 'general' AND k.confidence IN ('manual-review', 'verified-run')
                    AND s.source_type IN ('git','drive')
                    AND lower(s.locator) NOT LIKE 'https://github.com/southpaw302/neuralmesh/%'
                   THEN 'general'
               WHEN k.kind = 'lesson' AND k.confidence = 'manual-review'
                    AND s.source_type = 'workflow' AND s.title = 'Private owner correction'
                   THEN 'reviewed-lesson'
               WHEN k.kind IN ('memory-semantic', 'memory-procedural')
                    AND s.source_type = 'workflow' AND s.title = 'Private owner memory receipt'
                    AND EXISTS (SELECT 1 FROM memories m WHERE m.project_id = k.project_id
                                AND m.source_ref = s.id AND m.content = k.body
                                AND m.kind = substr(k.kind, 8) AND m.consent = 'explicit')
                   THEN 'owner-memory'
               WHEN k.kind NOT LIKE 'memory-%' AND k.kind NOT IN ('general', 'lesson')
                    AND (k.confidence IN ('manual-review', 'verified-run') OR
                         (k.confidence IN ('documented', 'source-present') AND s.revision <> ''))
                   THEN 'project-knowledge'
           END AS category,
           newer.id IS NULL AS unsuperseded,
           NOT EXISTS (SELECT 1 FROM metadata m
                       WHERE s.locator LIKE :self_source || s.revision || '/%'
                         AND m.key = 'self-file:' || substr(s.locator, length(:self_source || s.revision || '/') + 1)
                         AND json_extract(CASE WHEN json_valid(m.value) THEN m.value ELSE '{}' END, '$.source') <> s.id
           ) AS current_source
    FROM knowledge k JOIN sources s ON s.id = k.source_id
    LEFT JOIN superseded newer ON newer.id = k.id
    WHERE k.project_id = :project AND (s.project_id IS NULL OR s.project_id = k.project_id)
), eligible AS (
    SELECT id, rowid, project_id, kind, substr(title, 1, 200) AS title,
           substr(body, 1, 2300) AS body, confidence,
           substr(locator, 1, 600) AS locator, revision, scope, category, reviewed
    FROM catalog
    WHERE (:purpose = 'history' AND category = 'history')
       OR (unsuperseded AND current_source AND (
           (:purpose = 'wiki' AND category = 'wiki')
           OR (:purpose = 'general' AND category = 'general')
           OR (:purpose = 'memory' AND category IN ('owner-memory', 'reviewed-lesson'))
           OR (:purpose = 'reference' AND category IN ('general', 'owner-memory', 'reviewed-lesson'))
           OR (:purpose = 'development' AND category = 'project-knowledge')
           OR (:purpose = 'evidence' AND category IN ('project-knowledge', 'general', 'owner-memory', 'reviewed-lesson'))
       ))
)
"""


def _project(db, name):
    if name is None:
        return project(db)
    rows = db.execute("SELECT id FROM projects WHERE lower(name) = lower(?) OR id = ? LIMIT 2", (name, name)).fetchall()
    return rows[0][0] if len(rows) == 1 else None


def _similarity(query_vector, raw):
    vector = VECTOR.unpack(raw)
    if not all(math.isfinite(x) for x in vector):
        return None
    return sum(a * b for a, b in zip(query_vector, vector))


def candidates(path, query, *, purpose="general", project_name=None, vector=None):
    if not isinstance(query, str) or not 1 <= len(query) <= 2000 or purpose not in ("evidence", "general", "history", "memory", "reference", "development", "wiki"):
        raise ValueError("Invalid retrieval request")
    if project_name is not None and (not isinstance(project_name, str) or not 1 <= len(project_name) <= 120):
        raise ValueError("Invalid project")
    if vector is not None and (not isinstance(vector, list) or len(vector) != 384 or
                               not all(type(x) in (float, int) and math.isfinite(x) for x in vector)):
        raise ValueError("Invalid query vector")

    terms = [t for t in re.findall(r"[^\W_]+", query[:500].casefold()) if t not in STOP][:16]
    with connect(path) as db:
        args = {"project": _project(db, project_name), "purpose": purpose, "self_source": SELF_SOURCE,
                "model": MODEL, "limit": LIMIT, "match": " OR ".join('"' + term + '"' for term in terms)}
        lexical = db.execute(ELIGIBLE + """
            SELECT e.*, v.vector_f32 FROM knowledge_search
            JOIN eligible e ON e.rowid = knowledge_search.rowid
            LEFT JOIN vectors v ON v.record_id = e.id AND v.model_id = :model
            WHERE knowledge_search MATCH :match
            ORDER BY bm25(knowledge_search), e.id LIMIT :limit
        """, args).fetchall() if terms else []
        semantic = []
        if vector is not None:
            db.create_function("brain_similarity", 1, lambda raw: _similarity(vector, raw), deterministic=True)
            semantic = db.execute(ELIGIBLE + """
                SELECT e.*, v.vector_f32 FROM eligible e
                JOIN vectors v ON v.record_id = e.id AND v.model_id = :model
                ORDER BY brain_similarity(v.vector_f32) DESC, e.id LIMIT :limit
            """, args).fetchall()

    ids = {row["id"] for row in lexical}
    rows = {row["id"]: dict(row) for row in (*lexical, *semantic)}
    for row in rows.values():
        row.pop("rowid")
        raw = row.pop("vector_f32")
        row["lexical"] = row["id"] in ids
        stored = VECTOR.unpack(raw) if raw else None
        row["vector"] = stored if stored and all(map(math.isfinite, stored)) else None
    return {"coverage": "hybrid" if vector is not None else "lexical", "records": list(rows.values())}


def main():
    try:
        request = json.loads(sys.stdin.read(26000))
        if not isinstance(request, dict) or sys.stdout.isatty():
            raise ValueError("Invalid private IPC request")
        print(json.dumps(candidates(sys.argv[1], **request), ensure_ascii=False, allow_nan=False))
    except Exception:
        raise SystemExit("Private query failed") from None


if __name__ == "__main__":
    main()
