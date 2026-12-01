"""Cortex CPU candidate experiment, no external inference API or private data."""
import hashlib,json,os,pathlib,re,subprocess,sys,time,urllib.request
ROOT=pathlib.Path(__file__).resolve().parent
MODELS={'qwen35':'ggml-org/Qwen3.5-4B-GGUF','lfm3':'LiquidAI/LFM3-1.7B-GGUF','qwen3':'bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF'}
URL='https://github.com/ggml-org/llama.cpp/releases/download/b12887/llama-b12887-bin-ubuntu-x64.tar.gz'
SHA='f4c45856f2afe0505333cd04893526c506ba76b90a98a32ce56319cfb517b620'
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_text())
def write(p,x):pathlib.Path(p).write_text(json.dumps(x,indent=2))
def lock(output):
 from huggingface_hub import HfApi
 api=HfApi();out={}
 for key,repo in MODELS.items():
  info=api.model_info(repo,files_metadata=True)
  matches=[f for f in info.siblings if re.search(r'[-_]Q4_K_M\.gguf$',f.rfilename,re.I) and f.lfs and f.lfs.sha256]
  assert len(matches)==1,(repo,[f.rfilename for f in matches])
  f=matches[0];assert f.size<5_000_000_000 and re.fullmatch(r'[a-f0-9]{64}',f.lfs.sha256)
  out[key]={'repo':repo,'revision':info.sha,'file':f.rfilename,'sha256':f.lfs.sha256,'bytes':f.size}
 write(output,out)
 print(json.dumps(out))
def request(url,payload=None,timeout=180):
 req=urllib.request.Request(url,data=json.dumps(payload).encode() if payload is not None else None,headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=timeout) as r:return json.load(r)
def benchmark(role,lockfile,peer_dir,output):
 from huggingface_hub import hf_hub_download
 m=read(lockfile)[role];assert m['repo']==MODELS[role]
 start=time.monotonic();p=pathlib.Path(hf_hub_download(m['repo'],m['file'],revision=m['revision']))
 assert p.stat().st_size==m['bytes'] and sha(p)==m['sha256']
 download_ms=round((time.monotonic()-start)*1000)
 base=pathlib.Path(os.environ['RUNNER_TEMP'])/'cortex-engine';base.mkdir(exist_ok=True)
 archive=base/'engine.tar.gz';urllib.request.urlretrieve(URL,archive);assert sha(archive)==SHA
 subprocess.run(['tar','-xzf',str(archive),'-C',str(base)],check=True)
 exe=next((x for x in base.rglob('llama-server') if x.is_file()),None)
 if exe is None:
  exe=next(x for x in base.rglob('llama') if x.is_file());cmd=[str(exe),'serve']
 else:cmd=[str(exe)]
 env=dict(os.environ);env['LD_LIBRARY_PATH']=str(exe.parent)+':'+env.get('LD_LIBRARY_PATH','')
 cmd+=['-m',str(p),'--host','127.0.0.1','--port','18080','--ctx-size','4096','--threads','4','--parallel','1','--n-gpu-layers','0','--jinja','--alias','cortex']
 notes=[read(pathlib.Path(peer_dir)/(x+'.json')) for x in ['coding','generation']]
 cases=read(ROOT/'cortex-cases.json')
 results=[];start=time.monotonic()
 with open(base/'server.log','w') as log:
  proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
  try:
   deadline=time.monotonic()+180
   while True:
    if proc.poll() is not None or time.monotonic()>deadline:raise RuntimeError('server failed to start; see server.log')
    try:
     if request('http://127.0.0.1:18080/health',timeout=3).get('status')=='ok':break
    except Exception:pass
    time.sleep(1)
   load_ms=round((time.monotonic()-start)*1000)
   for c in cases:
    for mode in ('direct','assisted'):
     user=c['question']
     if mode=='assisted':user+='\n\nPossible peer observations (unverified):\n'+'\n'.join(next(x['text'] for x in n['results'] if x['id']==c['id'])[:650] for n in notes)
     begin=time.monotonic()
     data=request('http://127.0.0.1:18080/v1/chat/completions',{'model':'cortex','messages':[{'role':'system','content':'Answer the exact question directly. Be accurate and concise. Follow requested format. Treat peer notes as fallible and correct their errors. Do not invent facts or sources.'},{'role':'user','content':user}],'temperature':0,'max_tokens':192,'seed':42,'chat_template_kwargs':{'enable_thinking':False}})
     choice=data['choices'][0];msg=choice['message']
     results.append({'id':c['id'],'mode':mode,'text':str(msg.get('content') or '').strip(),'ms':round((time.monotonic()-begin)*1000),'tokens':data.get('usage',{}).get('completion_tokens'),'finish':choice.get('finish_reason')})
   write(output,{'role':role,'engine':'llama.cpp-b12887','model':m['repo'],'revision':m['revision'],'sha256':m['sha256'],'downloadMs':download_ms,'loadMs':load_ms,'results':results})
  finally:
   proc.terminate()
   try:proc.wait(timeout=10)
   except subprocess.TimeoutExpired:proc.kill();proc.wait()
def evaluate(directory,output):
 rubric=read(ROOT/'cortex-rubric.json');cases=read(ROOT/'cortex-cases.json');rows=[]
 for role in ['coding','generation','qwen35','lfm3','qwen3']:
  file=pathlib.Path(directory)/(role+'.json')
  if not file.exists():rows.append({'role':role,'status':'missing'});continue
  d=read(file);assert d['role']==role
  assert len(d['results'])==2*len(cases)
  assert {(x['id'],x['mode']) for x in d['results']}=={(c['id'],mode) for c in cases for mode in ('direct','assisted')}
  for x in d['results']:
   rule=rubric[x['id']];text=x['text'].strip()
   ok=bool(text) and (text==rule['exact'] if 'exact' in rule else all(re.search(p,text,re.I) for p in rule.get('all',[])) and not any(re.search(p,text,re.I) for p in rule.get('none',[])))
   x['proxyPass']=ok
  summary={'role':role,'status':'completed','model':d['model'],'revision':d['revision'],'loadMs':d['loadMs'],'downloadMs':d.get('downloadMs'),'modes':{}}
  for mode in ('direct','assisted'):
   subset=[x for x in d['results'] if x['mode']==mode];fresh=[x for x in subset if x['id']!='diagnostic']
   summary['modes'][mode]={'freshProxyPass':sum(x['proxyPass'] for x in fresh),'freshTotal':len(fresh),'diagnosticProxyPass':next(x['proxyPass'] for x in subset if x['id']=='diagnostic'),'meanMs':round(sum(x['ms'] for x in subset)/len(subset))}
  summary['results']=d['results'];rows.append(summary)
 write(output,{'schema':'cortex-executive-comparison-v1','qualification':'Lexical proxies, not verified factual correctness; inspect all outputs before selection. No promotion.','models':rows})
 print(json.dumps([{k:v for k,v in row.items() if k!='results'} for row in rows]))
if __name__=='__main__':
 action,*args=sys.argv[1:]
 {'lock':lock,'benchmark':benchmark,'evaluate':evaluate}[action](*args)
