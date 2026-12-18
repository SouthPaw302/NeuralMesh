"""Qualify project-scoped retrieval without emitting private data."""
import sys
from . import authorized_restore, connect, search

def main():
    try:
        path = sys.argv[1]
        authorized_restore(path)
        with connect(path) as db:
            candidates = db.execute(
                "SELECT project_id,title FROM knowledge WHERE project_id IS NOT NULL ORDER BY id"
            ).fetchall()
        projects = {r[0] for r in candidates}
        if len(projects) < 2:
            raise ValueError("Insufficient project coverage")
        verified = set()
        for project, title in candidates:
            if project in verified or not title:
                continue
            rows = search(path, title[:500], project=project, limit=10)
            if not rows:
                continue
            if any(r["project_id"] != project or not r["locator"] for r in rows):
                raise ValueError("Scope or provenance failure")
            if search(path, title[:500], project="__agent_nonexistent_project__", limit=10):
                raise ValueError("Unknown project returned data")
            verified.add(project)
            if len(verified) >= 2:
                break
        if len(verified) < 2:
            raise ValueError("Insufficient scoped retrieval")
        print("PROJECT_RETRIEVAL=true PROJECT_ISOLATION=true SOURCE_PROVENANCE=true")
    except Exception:
        print("PROJECT_CONTEXT_VERIFICATION_FAILED")
        raise SystemExit(1) from None

if __name__ == "__main__":
    main()
