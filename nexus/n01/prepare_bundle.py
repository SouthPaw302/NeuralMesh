"""Run explicitly on an internet-connected Linux x86_64 machine, not in the restricted sandbox."""
import argparse, hashlib, json, os, pathlib, platform, shutil, subprocess, urllib.request, urllib.error
REPO='onnx-community/SmolLM2-135M-Instruct-ONNX'
REV='b8a5c0f183b78c55955a5364f610c36668b5e681'
WEIGHT='onnx/model_q4.onnx'
SHA='eb0d67c7e3b7d40f42d681b5f2eff4cef78968afe3f76c954f987dd870327a2a'
SIZE=180581125
FILES=['config.json','tokenizer.json','tokenizer_config.json','generation_config.json','README.md',WEIGHT]
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('directory'); a=ap.parse_args()
    if platform.system()!='Linux' or platform.machine()!='x86_64': raise SystemExit('Use Linux x86_64 to match NEXUS sandbox')
    root=pathlib.Path(a.directory).resolve(); root.mkdir(exist_ok=False,parents=True)
    model=root/'models'/'smollm2'; model.mkdir(parents=True)
    for name in FILES:
        p=model/name; p.parent.mkdir(parents=True,exist_ok=True)
        url=f'https://huggingface.co/{REPO}/resolve/{REV}/{name}'
        req=urllib.request.Request(url,headers={'User-Agent':'NEXUS-model-bundle/0.1'})
        print(f'Fetching {name}',flush=True)
        try:
            with urllib.request.urlopen(req,timeout=120) as src,p.open('wb') as out: shutil.copyfileobj(src,out)
        except urllib.error.HTTPError as e:
            if name in ('generation_config.json','README.md') and e.code==404:
                print(f'Optional {name} not present at pinned revision',flush=True); continue
            raise RuntimeError(f'Failed to fetch required {name}: HTTP {e.code}') from None
        print(f'Fetched {name}: {p.stat().st_size} bytes',flush=True)
    # Model cards are documentation, not inference assets. Preserve upstream sources.
    (root/'MODEL_SOURCES.txt').write_text(f'Quantized model: https://huggingface.co/{REPO}/tree/{REV}\nOriginal model: https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct\nVerify applicable upstream license before further distribution.\n')
    weight=model/WEIGHT
    if weight.stat().st_size!=SIZE or digest(weight)!=SHA: raise SystemExit('Pinned weight verification failed')
    (root/'package.json').write_text(json.dumps({'private':True,'type':'module','dependencies':{'@huggingface/transformers':'3.5.2'}},indent=2))
    env=dict(os.environ,ONNXRUNTIME_NODE_INSTALL_CUDA='skip')
    subprocess.run(['npm','install','--omit=dev','--no-audit','--no-fund'],cwd=root,env=env,check=True)
    shutil.copyfile(pathlib.Path(__file__).with_name('qualify.mjs'),root/'qualify.mjs')
    manifest={'repo':REPO,'revision':REV,'weight_sha256':SHA,'weight_bytes':SIZE,'runtime':'@huggingface/transformers@3.5.2','platform':platform.platform(),'node':subprocess.check_output(['node','-v'],text=True).strip(),'files':{str(p.relative_to(root)):digest(p) for p in sorted(root.rglob('*')) if p.is_file() and not p.is_symlink()}}
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Bundle prepared; run node qualify.mjs in that directory before archiving.')
if __name__=='__main__': main()
