"""Scope-aware SQLite memory with transparent concept vectors (not neural embeddings)."""
import hashlib,json,math,re,sqlite3
from pathlib import Path
from contextlib import closing

CONCEPTS = (
 ("memory","recall","remember","retention","retrieve","retrieval","storage","archive"),
 ("math","arithmetic","sum","addition","calculate","total"),
 ("network","communication","message","mailbox","exchange","protocol"),
 ("speed","latency","performance","efficiency","runtime","timing"),
 ("restore","restoration","recovery","checkpoint","resume","backup"),
 ("learn","learning","training","train","fit","adapt"),
 ("worker","runner","specialist","process","executor"),
 ("hash","digest","checksum","integrity","verification"),
 ("text","word","words","document","writing","language"),
 ("temperature","celsius","fahrenheit","thermal","heat"),
)
MAP = {w:f"concept:{i}" for i, group in enumerate(CONCEPTS) for w in group}
def tokens(text): return re.findall(r"[a-z0-9]+",text.lower())
def vector(text,semantic=True):
    out={}
    for word in tokens(text):
        key=MAP.get(word,word) if semantic else word
        out[key]=out.get(key,0)+1
    norm=math.sqrt(sum(x*x for x in out.values())) or 1
    return {k:v/norm for k,v in out.items()}
def similarity(a,b): return sum(v*b.get(k,0) for k,v in a.items())
def digest(value): return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def bounded(s,n): return isinstance(s,str) and 0<len(s.strip())<=n

class Memory:
    def __init__(self,path):
        self.path=Path(path)
        with closing(self.connect()) as c:
            c.execute("""CREATE TABLE IF NOT EXISTS memory(
            scope TEXT NOT NULL, id TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL,
            confidence REAL NOT NULL, sha TEXT NOT NULL, PRIMARY KEY(scope,id), UNIQUE(scope,sha))""")
            c.commit()
    def connect(self): return sqlite3.connect(self.path,timeout=10)
    def put(self,scope,text,source,confidence):
        if not all(bounded(x,n) for x,n in [(scope,64),(text,10000),(source,256)]) or type(confidence) not in (int,float) or not 0<=confidence<=1:
            raise ValueError("invalid memory")
        entry={"scope":scope,"text":text,"source":source,"confidence":float(confidence)}
        sha=digest(entry)
        with closing(self.connect()) as c:
            c.execute("INSERT OR IGNORE INTO memory VALUES(?,?,?,?,?,?)",(scope,sha,text,source,float(confidence),sha));c.commit()
        return sha
    def rows(self,scope):
        if not bounded(scope,64):raise ValueError("invalid scope")
        with closing(self.connect()) as c:
            rows=c.execute("SELECT scope,id,text,source,confidence,sha FROM memory WHERE scope=? ORDER BY id",(scope,)).fetchall()
        out=[]
        for s,i,t,p,v,h in rows:
            entry={"scope":s,"text":t,"source":p,"confidence":v}
            if digest(entry)!=h or i!=h:raise ValueError("memory integrity failure")
            out.append({**entry,"id":i})
        return out
    def search(self,scope,query,k=5,semantic=True):
        if not bounded(query,2000) or type(k)!=int or not 1<=k<=20:raise ValueError("invalid query")
        q=vector(query,semantic); rows=self.rows(scope)
        ranked=[{**row,"score":similarity(q,vector(row["text"],semantic))} for row in rows]
        return sorted((r for r in ranked if r["score"]>0),key=lambda r:(-r["score"],r["id"]))[:k]
    def snapshot(self,dest):
        dest=Path(dest)
        if dest.exists():raise FileExistsError(dest)
        with closing(self.connect()) as source, closing(sqlite3.connect(dest)) as target:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0]!="ok":raise ValueError("backup failed")
