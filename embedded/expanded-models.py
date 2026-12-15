"""Lock and fetch every selected graph, external tensor and config file."""
import argparse, hashlib, json
from pathlib import Path
from huggingface_hub import HfApi, snapshot_download, hf_hub_download

ROOT=Path(__file__).resolve().parent
SPEC=json.loads((ROOT/"expanded-models.json").read_text())
def digest(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for chunk in iter(lambda:f.read(1048576),b""): h.update(chunk)
    return h.hexdigest()
def lock(out):
    result={}
    for role,m in SPEC.items():
        info=HfApi().model_info(m["repo"],files_metadata=True)
        files={x.rfilename:x for x in info.siblings}
        assert all(x in files for x in m["files"]), (role, list(files))
        selected=set(m["files"])
        for n in files:
            if any(n.startswith(x+"_data") for x in m["files"]): selected.add(n)
            if "/" not in n and n.endswith((".json",".txt",".model",".tiktoken",".spm")): selected.add(n)
        hashes={}
        for n in sorted(selected):
            f=files[n]
            if f.lfs and f.lfs.sha256: hashes[n]={"sha256":f.lfs.sha256,"bytes":f.size}
            else:
                p=Path(hf_hub_download(m["repo"],n,revision=info.sha))
                hashes[n]={"sha256":digest(p),"bytes":p.stat().st_size}
        result[role]={**m,"revision":info.sha,"artifacts":hashes}
        print(role,info.sha,sum(f["bytes"] for f in hashes.values()),flush=True)
    Path(out).write_text(json.dumps(result,indent=2)+"\n")
def download(role,lockfile):
    m=json.loads(Path(lockfile).read_text())[role]
    assert all(m[k]==v for k,v in SPEC[role].items())
    root=ROOT/"models"/m["repo"]
    def ready():
        return all((root/n).is_file() and (root/n).stat().st_size==f["bytes"] and digest(root/n)==f["sha256"]
                   for n,f in m["artifacts"].items())
    if ready():
        print("Verified cached model",role,m["revision"],flush=True)
        return
    else:
        snapshot_download(m["repo"],revision=m["revision"],local_dir=root,allow_patterns=list(m["artifacts"]),max_workers=4)
    for n,f in m["artifacts"].items():
        p=root/n
        assert p.stat().st_size==f["bytes"] and digest(p)==f["sha256"],n
    print("verified",role,m["revision"],flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["lock","download"])
    p.add_argument("--role")
    p.add_argument("--lock",default=str(ROOT/"expanded-model-lock.json"))
    a=p.parse_args()
    if a.command=="lock":lock(a.lock)
    else:download(a.role,a.lock)
