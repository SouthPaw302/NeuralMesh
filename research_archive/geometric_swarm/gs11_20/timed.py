"""Explicit slot admission and request-level active time using pinned single-slot server."""
from __future__ import annotations
import sys,pathlib,asyncio,time,collections
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent))
from backends import ModelPool
class TimedPool:
 def __init__(self,cache,lock,logdir):
  self.pool=ModelPool(cache,lock,logdir,max_inflight=2,slots=1)
  self.gate=asyncio.Semaphore(2)
  self.model_gates=collections.defaultdict(lambda:asyncio.Semaphore(1))
  self.inflight=0;self.peak=0
 async def call(self,model,role,prompt,cap,seed):
  queued=time.perf_counter()
  # Model gate first: multiple waiting requests for one model cannot starve unrelated slots.
  async with self.model_gates[model]:
   async with self.gate:
    granted=time.perf_counter();before=model in self.pool.servers;server=await self.pool.ensure(model);ready=time.perf_counter()
    self.inflight+=1;self.peak=max(self.peak,self.inflight);self.pool.inflight_by_model[model]=self.pool.inflight_by_model.get(model,0)+1
    try:d,m,raw=await asyncio.to_thread(server.complete,role,prompt,cap,seed)
    finally:self.inflight-=1;self.pool.inflight_by_model[model]-=1
    end=time.perf_counter()
    m={**m,"queue_wait_ms":round((granted-queued)*1000,3),"cold_load_ms":round((ready-granted)*1000,3)if not before else 0.,"active_inference_ms":round((end-ready)*1000,3),"verification_ms":0.,"active_request_scope":"local HTTP request with one admitted request/one server slot; includes prompt eval, decode, streaming, HTTP overhead, not just kernel time"}
    return d,m,raw
 def close(self):self.pool.close()
