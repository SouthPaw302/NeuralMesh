"""Private IPC; lexical and stored-vector retrieval, no public stdout."""
import json,re,struct,sys
from . import connect,search
from .maintenance import MODEL
STOP=set("a an the what which who is are was were did do does we our i you me my about in on for to of and or with from please tell explain search knowledge find project projects second brain".split())
def candidates(path,query,scope=None):
    terms=[t for t in re.findall(r"[^\W_]+",query.casefold()) if t not in STOP][:16]
    lexical=search(path," ".join(terms)[:500],limit=25) if terms else []
    ids={r["id"] for r in lexical}
    with connect(path) as db:
        where=" WHERE lower(p.name) IN ('neuralmesh','southpaw302/neuralmesh') AND s.scope='public' AND k.kind NOT LIKE 'memory-%'" if scope=="public-self" else ""
        rows=db.execute("""SELECT k.id,k.project_id,k.kind,k.title,k.body,k.confidence,s.locator,s.revision,s.scope,v.vector_f32
          FROM knowledge k JOIN sources s ON s.id=k.source_id JOIN projects p ON p.id=k.project_id LEFT JOIN vectors v ON v.record_id=k.id AND v.model_id=?"""+where+
          " ORDER BY k.id LIMIT 513",(MODEL,)).fetchall()
    # Fail closed on the bounded public-self scan; never fall back to unfiltered private rows.
    pool=[dict(r) for r in rows] if len(rows)<=512 else ([] if scope=="public-self" else lexical)
    out=[]
    for r in pool:
        raw=r.pop("vector_f32",None)
        out.append({**r,"lexical":r["id"] in ids,"title":r["title"][:200],"body":r["body"][:2300],"locator":r["locator"][:600],"vector":struct.unpack("<384f",raw) if raw else None})
    return {"coverage":"all" if len(rows)<=512 else "lexical-candidates","records":out}
def main():
    try:
        q=json.loads(sys.stdin.read(8192))
        scope=None
        if isinstance(q,dict):
            assert q.get("scope")=="public-self" and set(q)=={"query","scope"}
            scope=q["scope"]; q=q["query"]
        assert isinstance(q,str) and 1<=len(q)<=2000 and not sys.stdout.isatty()
        print(json.dumps(candidates(sys.argv[1],q,scope),ensure_ascii=False))
    except Exception: raise SystemExit("Private query failed") from None
if __name__=="__main__": main()
