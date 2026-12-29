from agent_swarm.store import SwarmStore
import tempfile,threading,time,json,statistics
from pathlib import Path
def stats(v):
 v.sort()
 return {'median_ms':statistics.median(v),'p95_ms':v[int(len(v)*.95)]}
out={}
for concurrency in (1,4):
 with tempfile.TemporaryDirectory() as d:
  db=Path(d)/'swarm.db'; s=SwarmStore(db);s.close()
  results=[];errors=[]
  def run(slot):
   try:
    x=SwarmStore(db); times=[]
    for i in range(slot*240//concurrency,(slot+1)*240//concurrency):
     t=time.perf_counter();x.post_message('coordinator',f'Synthetic payload {i}');times.append((time.perf_counter()-t)*1000)
    x.close();results.extend(times)
   except Exception as e:errors.append(str(e))
  t=time.perf_counter()
  if concurrency==1:run(0)
  else:
   jobs=[threading.Thread(target=run,args=(i,)) for i in range(concurrency)]
   for j in jobs:j.start()
   for j in jobs:j.join()
  wall=(time.perf_counter()-t)*1000
  s=SwarmStore(db); rows=s.read_messages(since=0,channel='*',limit=300)
  out[concurrency]={'wall_ms':wall,'rows':len(rows),'unique_sequences':len({r.seq for r in rows}),'unique_payloads':len({r.text for r in rows}),'errors':errors,**stats(results)};s.close()
with tempfile.TemporaryDirectory() as d:
 s=SwarmStore(Path(d)/'swarm.db');m1=s.post_message('coordinator','repeat');m2=s.post_message('coordinator','repeat');out['retry']={'duplicate_payload_distinct_sequences':m1.seq!=m2.seq};s.close()
print(json.dumps(out,indent=2))
