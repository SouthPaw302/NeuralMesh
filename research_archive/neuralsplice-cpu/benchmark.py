import contextlib,json,os,pathlib,signal,socket,subprocess,time,urllib.request,statistics,sys
P=pathlib.Path.cwd(); R=P/'results'; spec=json.loads((R/'preregistration.json').read_text()); model=P/'cache/cortex.gguf'; native=P/'upstream/layer-splice/native'; env=dict(os.environ,CUDA_VISIBLE_DEVICES='',SPLICE_NO_PERSIST='1',HF_HUB_OFFLINE='1',PYTHONPATH=str(native.parent),LS_LLAMACPP_BIN='/nonexistent',LS_LLAMACPP_CPU_BIN=str(native/'ls-worker-llamacpp'),SPLICE_CORE_BIN=str(native/'splice-core/zig-out/bin/splice-core'),LS_TOKENIZER_BIN=str(native/'ls-tokenizer'),LS_LLAMA_SERVER_BIN=str(P/'llama/build-ls/bin/llama-server'),XDG_CACHE_HOME=str(P/'cache/xdg'),XDG_STATE_HOME=str(P/'cache/state'),XDG_RUNTIME_DIR=str(P/'cache/runtime'))

def req(port,path,body=None,timeout=180):
 data=None if body is None else json.dumps(body).encode(); request=urllib.request.Request(f'http://127.0.0.1:{port}{path}',data=data,headers={'Content-Type':'application/json'}); start=time.perf_counter()
 with urllib.request.urlopen(request,timeout=timeout) as r: out=json.load(r)
 return out,time.perf_counter()-start

def new_port():
 with socket.socket() as s: s.bind(('127.0.0.1',0)); return s.getsockname()[1]

@contextlib.contextmanager
def server(arm):
 port=new_port(); direct=arm.startswith('direct'); log=(R/(arm+'.log')).open('w'); t=time.perf_counter()
 if direct:
  bin=P/('cache/stock/llama-b12887/llama-server' if arm=='direct-stock' else 'llama/build-ls/bin/llama-server'); cmd=[str(bin),'-m',str(model),'--host','127.0.0.1','--port',str(port),'-c','2048','-t','8','-tb','8','-ngl','0','--parallel','1','--temp','0','-b','2048','-ub','512']
 else:
  cmd=[sys.executable,'-m','layersplice.splice_cli','serve','--model',str(model),'--port',str(port),'--n-ctx','2048','--splice-only','--no-persist-state','--no-tokenizer','--metacontroller','online' if arm=='splice-online' else 'off','--meta-max-k','3','--spec-k','0','--session',f'ns-{arm}-{os.getpid()}']
  # Exact CLI-derived worker plan, no ambient GPU, explicit 8 threads.
  raw=subprocess.check_output(cmd+['--dry-run'],env=env,text=True,stderr=log); plan=json.loads(raw[raw.index('{'):]); (R/(arm+'-plan.json')).write_text(json.dumps(plan,indent=2)); worker=plan['plan']['stages'][0]['argv']; print('PLAN',arm,worker,flush=True)
 proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,start_new_session=True)
 try:
  while time.perf_counter()-t<150:
   if proc.poll() is not None: raise RuntimeError(f'{arm} exited {proc.returncode}')
   try:
    check,_=req(port,'/health' if direct else '/v1/splice/ready',timeout=2)
    if direct or check.get('ready'): break
   except Exception: pass
   time.sleep(.3)
  else: raise TimeoutError(arm)
  print('READY',arm,round(time.perf_counter()-t,2),flush=True); yield port
 finally:
  with contextlib.suppress(ProcessLookupError):os.killpg(proc.pid,signal.SIGTERM)
  try: proc.wait(15)
  except subprocess.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL);proc.wait()
  log.close()

def run_arm(arm, tokenized):
 out=[]
 with server(arm) as port:
  direct=arm.startswith('direct')
  if not tokenized:
   tokenized={p['id']:req(port,'/tokenize',{'content':p['text'],'add_special':True})[0]['tokens'] for p in spec['prompts']};(R/'tokens.json').write_text(json.dumps(tokenized))
  # Warm on unrelated token IDs (distinct from measured fixtures).
  def call(ids,limit):
   if direct:
    x,elapsed=req(port,'/completion',{'prompt':ids,'n_predict':limit,'temperature':0,'cache_prompt':False,'return_tokens':True,'seed':21}); return {'ids':x['tokens'],'text':x['content'],'wall_s':elapsed,'timings':x.get('timings'),'finish':x.get('stop_type')}
   x,elapsed=req(port,'/v1/completions',{'prompt_token_ids':ids,'max_tokens':limit,'temperature':0,'seed':21}); c=x['choices'][0]; return {'ids':c['token_ids'],'text':c['text'],'wall_s':elapsed,'finish':c['finish_reason']}
  call([40,1079,311],8)
  for p in spec['prompts']:
   v=call(tokenized[p['id']],spec['max_tokens']);v['prompt_id']=p['id'];v['tok_s_wall']=len(v['ids'])/v['wall_s'];out.append(v);print(arm,p['id'],len(v['ids']),round(v['wall_s'],3),round(v['tok_s_wall'],2),flush=True);(R/(arm+'.json')).write_text(json.dumps({'rows':out},indent=2))
  if not direct:
   stats,_=req(port,'/v1/splice/stats'); (R/(arm+'-stats.json')).write_text(json.dumps(stats,indent=2))
 return tokenized

if __name__=='__main__':
 tokenized=json.loads((R/'tokens.json').read_text()) if (R/'tokens.json').exists() else {}; arms=sys.argv[1:] or ['direct-stock','direct-patched','splice-k0','splice-online']; errors={}
 for arm in arms:
  try: tokenized=run_arm(arm,tokenized)
  except Exception as e: errors[arm]=str(e);print('FAIL',arm,repr(e),flush=True); (R/'errors.json').write_text(json.dumps(errors,indent=2))
 results={}
 for arm in ['direct-stock','direct-patched','splice-k0','splice-online']:
  p=R/(arm+'.json')
  if not p.exists():continue
  rows=json.loads(p.read_text())['rows']; results[arm]={'cases':len(rows),'wall_tok_s':sum(len(r['ids']) for r in rows)/sum(r['wall_s'] for r in rows),'median_wall_s':statistics.median(r['wall_s'] for r in rows)}
  if (R/'direct-patched.json').exists():
   base={r['prompt_id']:r['ids'] for r in json.loads((R/'direct-patched.json').read_text())['rows']};results[arm]['exact_vs_patched']=sum(r['ids']==base.get(r['prompt_id']) for r in rows)
  q=R/(arm+'-stats.json')
  if q.exists(): results[arm]['stats']=json.loads(q.read_text())
 (R/'summary.json').write_text(json.dumps({'arms':results,'errors':errors},indent=2)); print(json.dumps(results,indent=2),flush=True)
