"""Bounded private IPC only; never invoke this module with a public log as stdout."""
import json, re, sys
from . import connect, search

STOP=set("a an the what which who is are was were did do does we our i you me my about in on for to of and or with from please tell explain search knowledge find project projects second brain".split())
def candidates(path, query):
    terms=[t for t in re.findall(r"[^\W_]+",query.casefold()) if t not in STOP][:16]
    lexical=search(path," ".join(terms)[:500],limit=25) if terms else []
    # Small private seed supports exhaustive semantic ranking. Larger stores use bounded lexical candidates.
    with connect(path) as db:
        rows=db.execute("""SELECT k.id,k.project_id,k.kind,k.title,k.body,k.confidence,
           s.locator,s.revision,s.scope
           FROM knowledge k JOIN sources s ON s.id=k.source_id ORDER BY k.id LIMIT 129""").fetchall()
    pool=[dict(r) for r in rows] if len(rows)<=128 else lexical
    ids={r["id"] for r in lexical}
    return {"coverage":"all" if len(rows)<=128 else "lexical-candidates",
            "records":[{**r,"lexical":r["id"] in ids,
                        "title":r["title"][:200],"body":r["body"][:1800],
                        "locator":r["locator"][:600]} for r in pool]}

def main():
    try:
        q=json.loads(sys.stdin.read(8192))
        assert isinstance(q,str) and 1<=len(q)<=2000
        assert not sys.stdout.isatty()
        print(json.dumps(candidates(sys.argv[1],q),ensure_ascii=False))
    except Exception:
        raise SystemExit("Private query failed") from None

if __name__=="__main__": main()
