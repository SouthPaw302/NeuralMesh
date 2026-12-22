"""CPU-only conservative planning, not a claim of live fit or automatic dispatch."""
import json,os,shutil,sys
from pathlib import Path
GiB=1024**3
CANDIDATES=[
 {'name':'SmolLM2 135M Q4','parameters':135_000_000,'weight_bytes':180581125,'status':'local inference previously verified'},
 {'name':'Qwen2.5 Coder 0.5B','parameters':500_000_000,'weight_bytes':None,'status':'prior full-precision LoRA inference verified'},
 {'name':'LFM3 1.7B Q4','parameters':1_700_000_000,'weight_bytes':None,'status':'historical Cortex lock exists'},
 {'name':'Qwen3.5 4B Q4_K_M','parameters':4_000_000_000,'weight_bytes':3032091584,'status':'existing pinned Cortex candidate'},
 {'name':'Gemma 3 1B','parameters':1_000_000_000,'weight_bytes':None,'status':'research lead; not newly qualified'},
 {'name':'Phi-4 Mini 3.8B','parameters':3_800_000_000,'weight_bytes':None,'status':'historical research lead; not newly qualified'},
 {'name':'Nemotron 3 Nano 4B','parameters':4_000_000_000,'weight_bytes':None,'status':'historical research lead; exact identity and lock require verification'},
 {'name':'7B class Q4','parameters':7_000_000_000,'weight_bytes':None,'status':'capacity class, not a pinned model'},
 {'name':'14B class Q4','parameters':14_000_000_000,'weight_bytes':None,'status':'capacity class, not a pinned model'},
]
def admission(c,ram,disk,*,mode='inference',remote_budget=0):
 if type(ram) is not int or type(disk) is not int or min(ram,disk)<0 or type(remote_budget) is not int or not 0<=remote_budget<=1:raise ValueError('capacity/budget')
 if mode not in ('inference','lora','full-training'):raise ValueError('mode')
 # Q4 payload estimate only; full-weight training estimate includes FP32 weight, gradient and optimizer moments, no activation guarantee.
 w=c['weight_bytes'] or int(c['parameters']*.75)
 if mode=='inference':memory=w+2*GiB;storage=w+GiB
 elif mode=='lora':memory=c['parameters']*4+3*GiB;storage=c['parameters']*4+2*GiB
 else:memory=c['parameters']*16+4*GiB;storage=c['parameters']*8+2*GiB
 fits=ram>=memory and disk>=storage
 return {**c,'mode':mode,'estimated_memory_bytes':memory,'estimated_disk_bytes':storage,'decision':'local-estimate' if fits else 'reviewed-runner-candidate' if remote_budget else 'deferred','weight_size_measured':c['weight_bytes'] is not None,'auto_dispatch':False}
def main(root):
 # Memory available from /proc; Windows operator can supply measured stats separately.
 mem=int(next(x.split()[1] for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:')))*1024
 for p in ['/sys/fs/cgroup/memory.max','/sys/fs/cgroup/memory/memory.limit_in_bytes']:
  try:
   v=int(Path(p).read_text());mem=min(mem,v)
  except (OSError,ValueError):pass
 disk=shutil.disk_usage(root).free
 result={'ram_available':mem,'disk_available':disk,'cpu':os.cpu_count(),'gpu_verified':False,'plans':[admission(c,mem,disk,mode=m) for c in CANDIDATES for m in ['inference','lora','full-training']],'scope':'estimates only, no runner or PC dispatch'}
 assert admission(CANDIDATES[-1],1,1)['decision']=='deferred'
 assert admission(CANDIDATES[-1],1,1,remote_budget=1)['decision']=='reviewed-runner-candidate'
 assert admission(CANDIDATES[0],8*GiB,8*GiB)['decision']=='local-estimate'
 return result
if __name__=='__main__':print(json.dumps(main(sys.argv[1]),indent=2))
