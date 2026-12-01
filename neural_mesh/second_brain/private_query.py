"""Private IPC; lexical and stored-vector retrieval, no public stdout."""
import json,re,struct,sys
from . import connect,search
from .maintenance import MODEL
STOP=set("a an the what which who is are was were did do does we our i you me my about in on for to of and or with from please tell explain search knowledge find project projects second brain".split())
def candidates(path,query):
    terms=[t for t in re.findall(r"[^\W_]+",query.casefold()) if t not in STOP][:16]
    lexical=search(path," ".join(terms)[:500],limit=25) if terms else []
    ids={r["id"] for r in lexical}
    with connect(path) as db:
        rows=db.execute("""SELECT k.id,k.project_id,k.kind,k.title,k.body,k.confidence,s.locator,s.revision,s.scope,v.vector_f32
          FROM knowledge k JOIN sources s ON s.id=k.source_id LEFT JOIN vectors v ON v.record_id=k.id AND v.model_id=?
          ORDER BY k.id LIMIT 513""",(MODEL,)).fetchall()
    pool=[dict(r) for r in rows] if len(rows)<=512 else lexical
    if len(rows)>512 and pool:
        with connect(path) as db:
            for r in pool:
                v=db.execute("SELECT vector_f32 FROM vectors WHERE record_id=? AND model_id=?",(r["id"],MODEL)).fetchone()
                r["vector_f32"]=v[0] if v else None
    out=[]
    for r in pool:
        raw=r.pop("vector_f32",None)
        out.append({**r,"lexical":r["id"] in ids,"title":r["title"][:200],"body":r["body"][:2300],"locator":r["locator"][:600],"vector":struct.unpack("<384f",raw) if raw else None})
    return {"coverage":"all" if len(rows)<=512 else "lexical-candidates","records":out}
def main():
    try:
        q=json.loads(sys.stdin.read(8192))
        assert isinstance(q,str) and 1<=len(q)<=2000 and not sys.stdout.isatty()
        print(json.dumps(candidates(sys.argv[1],q),ensure_ascii=False))
    except Exception: raise SystemExit("Private query failed") from None
if __name__=="__main__": main()
