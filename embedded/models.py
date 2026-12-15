"""Resolve immutable model revisions and download only selected inference files."""
import argparse
import hashlib
import json
from pathlib import Path
from huggingface_hub import HfApi, snapshot_download

ROOT=Path(__file__).resolve().parent
MANIFEST=json.loads((ROOT/"models.json").read_text())

def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def lock(out):
    result={}
    for role,m in MANIFEST["models"].items():
        info=HfApi().model_info(m["repo"],files_metadata=True)
        files={x.rfilename:x for x in info.siblings}
        assert m["file"] in files and info.sha
        weight=files[m["file"]]
        assert weight.lfs and weight.lfs.sha256
        result[role]={**m,"revision":info.sha,"sha256":weight.lfs.sha256,"bytes":weight.size}
    Path(out).write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))

def download(role,lockfile):
    m=json.loads(Path(lockfile).read_text())[role]
    assert all(m[k]==v for k,v in MANIFEST["models"][role].items())
    root=ROOT/"models"/m["repo"]
    p=root/m["file"]
    marker=root/".stage26-verified-revision"
    ready=(role!="vision" and marker.is_file() and marker.read_text()==m["revision"]
           and (root/"config.json").is_file() and (root/"tokenizer.json").is_file()
           and p.is_file() and p.stat().st_size==m["bytes"] and sha(p)==m["sha256"])
    if ready:
        print("Verified cached weight",m["repo"],m["revision"],m["sha256"])
        return
    else:
        snapshot_download(m["repo"],revision=m["revision"],local_dir=root,
            allow_patterns=["*.json","*.txt","*.model","*.tiktoken",m["file"],m["file"]+"_data"],
            max_workers=4)
    assert p.stat().st_size==m["bytes"] and sha(p)==m["sha256"], "Model weight mismatch"
    marker.write_text(m["revision"])
    if role=="vision":
        from skimage import data
        from PIL import Image
        Image.fromarray(data.chelsea()).save(ROOT/"cat.png")
        Image.fromarray(data.astronaut()).save(ROOT/"astronaut.png")
    print("Verified downloaded weight",m["repo"],m["revision"],m["sha256"])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["lock","download"])
    p.add_argument("--role")
    p.add_argument("--lock",default="model-lock.json")
    a=p.parse_args()
    if a.command=="lock": lock(a.lock)
    else: download(a.role,a.lock)
