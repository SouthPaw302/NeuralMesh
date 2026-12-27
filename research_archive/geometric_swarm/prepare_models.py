"""Fetch exact pre-registered public model artefacts; no API keys or runner use."""
import argparse,pathlib,hashlib,json,urllib.request,tarfile,concurrent.futures
from backends import filehash
def retrieve(url,p,sha,n=None):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists() and (n is None or p.stat().st_size==n) and filehash(p)==sha:return
 tmp=p.with_suffix(p.suffix+".part")
 with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"NeuralMesh-GS/1"}),timeout=120) as r,tmp.open("wb") as f:
  while b:=r.read(8<<20):f.write(b)
 assert (n is None or tmp.stat().st_size==n) and filehash(tmp)==sha,"download mismatch"
 tmp.rename(p)
def main():
 p=argparse.ArgumentParser();p.add_argument("--cache",required=True);p.add_argument("--lock",default=str(pathlib.Path(__file__).with_name("model-lock.json")));a=p.parse_args();root=pathlib.Path(a.cache).resolve();l=json.load(open(a.lock))
 tasks=[]
 for role in ["worker","coder","cortex"]:
  m=l[role];tasks.append((f"https://huggingface.co/{m['repo']}/resolve/{m['revision']}/{m['file']}?download=true",root/m["file"],m["sha256"],m["bytes"]))
 e=l["embedding"];u=f"https://huggingface.co/{e['repo']}/resolve/{e['revision']}/"
 tasks.extend([(u+e["file"],root/"minilm/model.onnx",e["sha256"],e["bytes"]),(u+"tokenizer.json",root/"minilm/tokenizer.json",e["tokenizer"]["sha256"],e["tokenizer"]["bytes"])])
 en=l["cortex"]["engine"];tasks.append((en["url"],root/"engine.tar.gz",en["sha256"],None))
 with concurrent.futures.ThreadPoolExecutor(3) as q:list(q.map(lambda v:retrieve(*v),tasks))
 d=root/"engine";d.mkdir(exist_ok=True)
 with tarfile.open(root/"engine.tar.gz") as z:z.extractall(d,filter="data")
 print("Pinned artifacts verified.")
if __name__=="__main__":main()
