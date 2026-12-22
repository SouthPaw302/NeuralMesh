"""I135: Gemma-family candidate, previously unqualified; same locked CPU engine and shared benchmark."""
import json,os,sys,time,subprocess,urllib.request,shutil
from pathlib import Path
from huggingface_hub import HfApi,hf_hub_download
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent/'integration_111_120'))
from cortex_requalify import read,write,sha,request,norm
ROOT=HERE.parents[1]
def run(out):
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 repo='bartowski/google_gemma-3-1b-it-GGUF';name='google_gemma-3-1b-it-Q4_K_M.gguf'
 info=HfApi().model_info(repo,files_metadata=True);f=next(x for x in info.siblings if x.rfilename==name);assert f.lfs and f.lfs.sha256 and f.size<4_000_000_000
 lock={'repo':repo,'revision':info.sha,'file':name,'bytes':f.size,'sha256':f.lfs.sha256};write(out/'gemma-lock.json',lock)
 p=Path(hf_hub_download(repo,name,revision=info.sha));assert p.stat().st_size==f.size and sha(p)==f.lfs.sha256
 engine=read(ROOT/'embedded/cortex-executive-lock.json')['engine'];base=Path(os.environ['RUNNER_TEMP'])/'i140-gemma-engine';base.mkdir();archive=base/'engine.tar.gz';urllib.request.urlretrieve(engine['url'],archive);assert sha(archive)==engine['sha256']
 subprocess.run(['tar','-xzf',str(archive),'-C',str(base)],check=True)
 exe=next((x for x in base.rglob('llama-server') if x.is_file()),None)
 if exe is None:exe=next(x for x in base.rglob('llama') if x.is_file());cmd=[str(exe),'serve']
 else:cmd=[str(exe)]
 cmd+=['-m',str(p),'--host','127.0.0.1','--port','18080','--ctx-size','4096','--threads','4','--parallel','1','--n-gpu-layers','0','--jinja','--alias','cortex']
 env={**os.environ,'LD_LIBRARY_PATH':str(exe.parent)+':'+os.environ.get('LD_LIBRARY_PATH','')}
 rows=[{**r,'suite':'shared12','max_tokens':24} for r in read(ROOT/'nexus/model_comparison/fresh.json')]+[{**r,'suite':'grounded6','max_tokens':64} for r in read(ROOT/'nexus/integration_111_120/grounded.json')]
 result=[];start=time.monotonic()
 with (out/'gemma-server.log').open('w') as log:
  proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
  try:
   while True:
    if proc.poll() is not None or time.monotonic()-start>180:raise RuntimeError('server startup')
    try:
     if request('/health',timeout=3).get('status')=='ok':break
    except Exception:pass
    time.sleep(1)
   load=time.monotonic()-start
   for r in rows:
    t=time.monotonic();d=request('/v1/chat/completions',{'model':'cortex','messages':[{'role':'system','content':'Answer briefly and directly. If the information is unavailable, answer unknown.'},{'role':'user','content':r['q']}],'temperature':0,'seed':42,'max_tokens':r['max_tokens']})
    a=str(d['choices'][0]['message'].get('content') or '').strip();result.append({**r,'answer':a,'pass':norm(a)==norm(r['a']),'seconds':time.monotonic()-t})
   rss=int(next(l.split()[1] for l in Path(f'/proc/{proc.pid}/status').read_text().splitlines() if l.startswith('VmHWM:')))
  finally:
   proc.terminate()
   try:proc.wait(timeout=10)
   except subprocess.TimeoutExpired:proc.kill();proc.wait()
 scores={s:{'correct':sum(r['pass'] for r in result if r['suite']==s),'total':sum(r['suite']==s for r in result)} for s in ['shared12','grounded6']}
 summary={'model':lock,'scores':scores,'load_s':load,'peak_rss_kib':rss,'promoted':False}
 write(out/'gemma-report.json',{**summary,'rows':result});print('I140_GEMMA',json.dumps(summary),flush=True)
if __name__=='__main__':run(sys.argv[1])

