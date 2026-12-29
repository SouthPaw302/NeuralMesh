import json,threading,tempfile,time,urllib.request,urllib.error
from pathlib import Path
from agent_swarm.store import SwarmStore
from agent_swarm.web_server import SwarmWebServer
with tempfile.TemporaryDirectory() as d:
 db=Path(d)/'s.db';s=SwarmStore(db);s.add_member('worker',post_brief=False); server=SwarmWebServer(s,host='127.0.0.1',port=0,require_auth=True);url=server.start_in_thread();token=s.ensure_auth_token()
 def call(actor,auth):
  req=urllib.request.Request(url+'/mcp',data=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'post_message','arguments':{'text':'synthetic auth test','channel':'main'}}}).encode(),headers={'content-type':'application/json','X-Swarm-Agent':actor,**({'Authorization':'Bearer '+token} if auth else {})})
  try:
   with urllib.request.urlopen(req,timeout=3) as r:return r.status
  except urllib.error.HTTPError as ex:return ex.code
 try:
  out={'unauthenticated_write_status':call('coordinator',False),'authenticated_worker_status':call('worker',True),'same_token_coordinator_status':call('coordinator',True),'sender_values':[r.sender for r in s.read_messages(since=0,limit=10)]}
  measurements=[]
  for i in range(5):
   since=s.head_seq();r=SwarmStore(db);returned=[]
   def wait():returned.extend(r.wait_for_messages(since=since,viewer='worker',timeout=1,poll_interval=.15))
   w=threading.Thread(target=wait);w.start();time.sleep(.02);t=time.perf_counter();s.post_message('coordinator','@worker synthetic wake');w.join();measurements.append({'received':bool(returned),'ms':(time.perf_counter()-t)*1000});r.close()
  out['separate_store_wake']=measurements
  print(json.dumps(out,indent=2))
 finally:server.stop();s.close()
