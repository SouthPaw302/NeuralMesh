"""One CPU runner, two sequential exact-revision GGUF models, public test cases only."""
import hashlib,json,os,shutil,subprocess,sys,time,urllib.request,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def read(p):return json.loads(Path(p).read_text())
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,d):Path(p).write_text(json.dumps(d,indent=2))
def request(path,payload=None,timeout=120):
 req=urllib.request.Request('http://127.0.0.1:18080'+path,data=json.dumps(payload).encode() if payload is not None else None,headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=timeout) as r:return json.load(r)
def norm(s):return re.sub(r'[.!?]+$','',s.strip()).casefold()
def main(out,prior):
 from huggingface_hub import hf_hub_download
 out=Path(out);out.mkdir(parents=True,exist_ok=True);historical=read(prior);locked=read(ROOT/'embedded/cortex-executive-lock.json')
 assert all(historical['qwen35'][k]==locked[k] for k in ('repo','revision','file','sha256','bytes'))
 engine=locked['engine'];base=Path(os.environ['RUNNER_TEMP'])/'nexus-i120-engine';base.mkdir(exist_ok=False)
 archive=base/'engine.tar.gz';urllib.request.urlretrieve(engine['url'],archive);assert sha(archive)==engine['sha256']
 subprocess.run(['tar','-xzf',str(archive),'-C',str(base)],check=True)
 exe=next((x for x in base.rglob('llama-server') if x.is_file()),None)
 if exe is None:exe=next(x for x in base.rglob('llama') if x.is_file());cmd0=[str(exe),'serve']
 else:cmd0=[str(exe)]
 env={**os.environ,'LD_LIBRARY_PATH':str(exe.parent)+':'+os.environ.get('LD_LIBRARY_PATH','')}
 rows=read(ROOT/'nexus/model_comparison/fresh.json');assert len(rows)==12
 rows=[{**r,'suite':'shared12','max_tokens':24} for r in rows]+[{**r,'suite':'grounded6','max_tokens':64} for r in read(HERE/'grounded.json')]
 write(out/'questions.json',rows)
 outresults={};failures={}
 for role in ['qwen35','lfm3']:
  lock=historical[role];assert lock['repo'] in ('ggml-org/Qwen3.5-4B-GGUF','LiquidAI/LFM3-1.7B-GGUF') and re.fullmatch('[a-f0-9]{40}',lock['revision']) and re.fullmatch('[a-f0-9]{64}',lock['sha256'])
  try:
   free=shutil.disk_usage(base).free;assert free>=lock['bytes']+1024**3,'disk bound'
   mem=int(next(s.split()[1] for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:')))*1024;assert mem>=lock['bytes']+2*1024**3,'memory admission estimate'
   start=time.monotonic();p=Path(hf_hub_download(lock['repo'],lock['file'],revision=lock['revision']))
   assert p.stat().st_size==lock['bytes'] and sha(p)==lock['sha256']
   download=time.monotonic()-start
   cmd=cmd0+['-m',str(p),'--host','127.0.0.1','--port','18080','--ctx-size','4096','--threads','4','--parallel','1','--n-gpu-layers','0','--jinja','--alias','cortex']
   start=time.monotonic();result=[]
   with (out/(role+'-server.log')).open('w') as log:
    proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
    try:
     deadline=time.monotonic()+180
     while True:
      if proc.poll() is not None or time.monotonic()>deadline:raise RuntimeError('server unavailable')
      try:
       if request('/health',timeout=3).get('status')=='ok':break
      except Exception:pass
      time.sleep(1)
     load=time.monotonic()-start
     for r in rows:
      t=time.monotonic();data=request('/v1/chat/completions',{'model':'cortex','messages':[{'role':'system','content':'Answer briefly and directly. If the information is unavailable, answer unknown.'},{'role':'user','content':r['q']}],'temperature':0,'seed':42,'max_tokens':r['max_tokens'],'chat_template_kwargs':{'enable_thinking':False}})
      choice=data['choices'][0];answer=str(choice['message'].get('content') or '').strip()
      result.append({**r,'answer':answer,'pass':norm(answer)==norm(r['a']),'elapsed_s':time.monotonic()-t,'tokens':data.get('usage',{}).get('completion_tokens'),'finish':choice.get('finish_reason')})
     hwm=next((x.split()[1] for x in Path(f'/proc/{proc.pid}/status').read_text().splitlines() if x.startswith('VmHWM:')),None)
    finally:
     proc.terminate()
     try:proc.wait(timeout=10)
     except subprocess.TimeoutExpired:proc.kill();proc.wait()
   scores={s:{'correct':sum(x['pass'] for x in result if x['suite']==s),'total':sum(x['suite']==s for x in result),'mean_s':sum(x['elapsed_s'] for x in result if x['suite']==s)/sum(x['suite']==s for x in result)} for s in ['shared12','grounded6']}
   outresults[role]={'lock':lock,'load_s':load,'download_s':download,'peak_rss_kib':int(hwm) if hwm else None,'scores':scores}
   write(out/(role+'.json'),{**outresults[role],'rows':result});print('I120_MODEL',role,json.dumps(outresults[role]),flush=True)
  except Exception as e:failures[role]=f'{type(e).__name__}: {str(e)[:200]}';print('I120_FAILURE',role,failures[role],flush=True)
 write(out/'summary.json',{'models':outresults,'failures':failures,'scope':'strict short answer format; 12 shared prior questions + 6 additional source-grounded fixtures; no training or promotion; separate runtimes from previous 0.5B LoRA','promoted':False})
 if failures:sys.exit(1)
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
