"""Restore and verify actual private data; only public-safe boolean results are emitted."""
import sys
from . import authorized_restore, connect, search

def main():
    try:
        counts=authorized_restore(sys.argv[1])
        if counts["knowledge"]<1 or counts["projects"]<1:
            raise ValueError("Empty knowledge store")
        with connect(sys.argv[1]) as db:
            titles=[r[0] for r in db.execute("SELECT title FROM knowledge ORDER BY id LIMIT 10")]
        found=any(search(sys.argv[1],title[:500],limit=1) for title in titles if title)
        if not found: raise ValueError("FTS index has no matching records")
        print("DRIVE_AUTHENTICATED=true SQLITE_INTEGRITY=true SOURCE_RELATIONS=true PRIVATE_SEARCH=true")
    except Exception as e:
        # Allowlisted classification only; never print exceptions or account/file identifiers.
        status=getattr(e,"code",None)
        if not isinstance(status,int): status=getattr(getattr(e,"response",None),"status_code",None)
        code=status if status in (400,401,403,404,429,500,503) else "unclassified"
        print("PRIVATE_RESTORE_FAILED status="+str(code))
        raise SystemExit(1) from None
if __name__=="__main__": main()
