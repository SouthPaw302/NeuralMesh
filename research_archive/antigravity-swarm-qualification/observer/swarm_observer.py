"""Read-only local swarm event observer. No provider traffic, hidden reasoning, or credentials.
Reads ONLY the board/roster/meta for the explicitly supplied authorized session.
Outputs hash-chained normalized NDJSON. Board text is opt-in for synthetic tasks.
"""
import argparse, hashlib, json, os, re, stat, time
from pathlib import Path

SCHEMA="NEXUS/SWARM-TRACE/1"
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
DIGEST=lambda data:hashlib.sha256(data).hexdigest()
def encoded(data):return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def safe(name):return name if isinstance(name,str) and NAME.fullmatch(name) else "unknown"
def text_safe(text):
    # Opt-in synthetic board only. Do not send arbitrary production messages outside the host.
    text=re.sub(r'file://[^\s)]+','[file]',str(text))
    text=re.sub(r'/(?:workspace|home|tmp)/[^\s)]+','[local-path]',text)
    text=re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}','[email]',text)
    return text[:4096]

class Trace:
    def __init__(self,path):
        self.path=Path(path);self.f=self.path.open("x",encoding="utf-8")
        self.start=time.monotonic();self.i=0;self.previous="0"*64
    def emit(self,kind,**fields):
        self.i+=1
        record={"schema":SCHEMA,"event_id":self.i,"observed_ms":round((time.monotonic()-self.start)*1000,3),"kind":kind,"prev_sha256":self.previous,**fields}
        record["sha256"]=DIGEST(encoded(record));self.previous=record["sha256"]
        self.f.write(json.dumps(record,ensure_ascii=True)+"\n");self.f.flush()
    def close(self):self.f.close()

class Observer:
    FIELDS=("role","desired_state","desired_model","applied_model","phase","wake_mode","wait_since","last_read_seq","last_nudged_seq","last_park_blocked_seq","killed","model","workspace_mode")
    def __init__(self,board_dir,trace,*,include_text=False):
        self.root=Path(board_dir);self.trace=trace;self.text=include_text
        self.offset=0;self.identity=None;self.partial=b"";self.seqs=set();self.head=0;self.roster={};self.meta=None
    def _file(self,name):
        p=self.root/name
        if self.root.is_symlink() or p.is_symlink():raise ValueError("symlink input rejected")
        if not p.exists():return None
        if not stat.S_ISREG(p.stat().st_mode):raise ValueError("nonregular input rejected")
        return p
    def _json(self,name):
        p=self._file(name)
        if p is None:return None
        if p.stat().st_size>2*1024*1024:raise ValueError("metadata too large")
        try:return json.loads(p.read_bytes())
        except (json.JSONDecodeError,UnicodeError,FileNotFoundError):return None
    def poll(self):
        meta=self._json("swarm.json")
        if isinstance(meta,dict):
            filtered={k:meta.get(k) for k in ("version","backend","created_at")}
            if filtered!=self.meta:self.trace.emit("swarm_meta",**filtered);self.meta=filtered
        roster=self._json("members.json")
        if isinstance(roster,dict) and isinstance(roster.get("members"),dict):
            for name,raw in roster["members"].items():
                if not isinstance(raw,dict):continue
                key=safe(name)
                v={f:raw.get(f) for f in self.FIELDS if f in raw and isinstance(raw[f],(str,int,bool,type(None)))}
                old=self.roster.get(key)
                if old!=v:
                    self.trace.emit("member_state",member=key,state=v,changed=[f for f in v if old is None or old.get(f)!=v[f]])
                    self.roster[key]=v
        p=self._file("board.jsonl")
        if not p:return
        st=p.stat();identity=(st.st_dev,st.st_ino)
        if self.identity is not None and (identity!=self.identity or st.st_size<self.offset):
            self.trace.emit("board_reset",old_head=self.head)
            self.offset=0;self.partial=b"";self.seqs.clear();self.head=0
        self.identity=identity
        with p.open("rb") as f:
            f.seek(self.offset)
            data=f.read(1024*1024);self.offset=f.tell()
        if not data:return
        self.partial+=data
        lines=self.partial.split(b"\n");self.partial=lines.pop()
        if len(self.partial)>1024*1024:
            self.trace.emit("oversize_partial");self.partial=b""
        for line in lines:
            if not line.strip():continue
            try:d=json.loads(line)
            except (json.JSONDecodeError,UnicodeError):
                self.trace.emit("malformed_board_line",line_sha256=DIGEST(line));continue
            seq=d.get("seq")
            if type(seq) is not int or seq<1:
                self.trace.emit("invalid_seq",line_sha256=DIGEST(line));continue
            if seq in self.seqs:
                self.trace.emit("duplicate_seq",seq=seq,line_sha256=DIGEST(line));continue
            if self.head and seq>self.head+1:self.trace.emit("sequence_gap",expected=self.head+1,actual=seq)
            if seq<self.head:self.trace.emit("out_of_order",head=self.head,seq=seq)
            self.seqs.add(seq);self.head=max(self.head,seq)
            text=d.get("text","")
            if not isinstance(text,str):text=""
            fields={"seq":seq,"agent":safe(d.get("agent")),"board_time":d.get("time"),"message_kind":safe(d.get("kind","post")),"channel":safe(d.get("channel","main")),"mentions":sorted(set(re.findall(r"(?<![\w@])@([a-zA-Z0-9_-]+)",text))),"done":"[done]" in text.lower(),"message_sha256":DIGEST(line),"text_bytes":len(text.encode()),"request_id_present":bool(d.get("request_id")),"author_reference_present":bool(d.get("author_conversation_id"))}
            if self.text:fields["board_text"]=text_safe(text)
            self.trace.emit("board_message",**fields)

def verify_chain(path):
    prev="0"*64;i=0
    with Path(path).open() as source:
        for line in source:
            r=json.loads(line);actual=r.pop("sha256")
            i+=1
            if r["event_id"]!=i or r["prev_sha256"]!=prev or DIGEST(encoded(r))!=actual:raise ValueError("trace hash-chain mismatch")
            prev=actual
    return {"records":i,"head_sha256":prev}
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("board_dir",type=Path);ap.add_argument("output",type=Path);ap.add_argument("--seconds",type=float,default=10);ap.add_argument("--include-synthetic-text",action="store_true");a=ap.parse_args()
    t=Trace(a.output);o=Observer(a.board_dir,t,include_text=a.include_synthetic_text)
    try:
        deadline=time.monotonic()+min(max(0,a.seconds),300)
        while time.monotonic()<deadline:o.poll();time.sleep(.05)
        o.poll()
    finally:t.close()
    print(json.dumps(verify_chain(a.output)))
