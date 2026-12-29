"""Bounded native CLI demonstration. Only inspect our newly launched synthetic session."""
import json,os,queue,re,subprocess,sys,threading,time
from pathlib import Path
from swarm_observer import Trace,Observer,verify_chain,safe
root=Path(sys.argv[1]).absolute();out=Path(sys.argv[2]).absolute();out.mkdir(exist_ok=False)
home=root/'home';cli=root/'bin'/'agy'
prompt=("/swarm Native asynchronous communication probe. Exactly two workers alpha and beta, Gemini Helium Low. "
"No terminal, files, external web or additional agents; only native board. Alpha: post @coordinator ALPHA_READY, then use swarm_wait for coordinator START before posting @beta DATA=703. "
"Beta: post @coordinator BETA_READY then use swarm_wait for @alpha DATA; on receiving DATA, read board and post @coordinator VERIFIED=1025 (703+322). "
"Coordinator: wait for BOTH distinct READY messages, then post @alpha START; wait for beta verification, check 703+322=1025, report result and finish. "
"Do not simulate any posts. Do not send START before both ready. Finish promptly; stop on quota or permission errors.")
env={**os.environ,"HOME":str(home)}
t=Trace(out/'trace.jsonl');q=queue.Queue();o=None;result=None;last_state=None
p=subprocess.Popen([str(cli),'--no-server','--sandbox','--mode','plan','--effort','low','--output-format','stream-json','--print-timeout','90s','-p',prompt],cwd=out,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
def reader():
    for line in p.stdout:
        try:q.put(json.loads(line))
        except json.JSONDecodeError:q.put({'event':'unparseable'})
    q.put(None)
threading.Thread(target=reader,daemon=True).start()
deadline=time.monotonic()+115;finished=False
try:
    while time.monotonic()<deadline:
        while True:
            try:d=q.get_nowait()
            except queue.Empty:break
            if d is None:finished=True;break
            event=d.get("event")
            if event=="init":
                sid=d.get('conversation_id')
                if not isinstance(sid,str) or not re.fullmatch(r'[0-9a-f-]{36}',sid):raise ValueError('unexpected native session identifier')
                o=Observer(home/'.gemini'/'antigravity-cli'/'brain'/sid/'.system_generated'/'swarm',t,include_text=True)
                t.emit("cli_init",advertised_tool_count=len(d.get("init",{}).get("tools",[])),expanded_swarm=any(v.get("name")=="swarm" for v in d.get("init",{}).get("expanded_commands",[])))
            elif event=="step_update":
                s=d.get("step_update",{})
                if s.get("step_type")=="tool":
                    ti=s.get("tool_info",{});args=ti.get("parameters",{})
                    if isinstance(args,str):
                        try:args=json.loads(args)
                        except ValueError:args={}
                    t.emit("coordinator_tool",tool=safe(s.get("tool_name")),state=safe(s.get("state")),step=s.get("step_index"),action=safe(args.get("action")) if isinstance(args,dict) and args.get("action") else None,duration_seconds=s.get("duration_seconds"))
                # Never serialize agent_response or hidden reasoning deltas.
            elif event=="result":
                result={k:v for k,v in d.get("result",{}).items() if k in ("status","duration_seconds","num_turns","usage")}
                t.emit("cli_result",**result)
        if o:o.poll()
        if finished and p.poll() is not None:
            if o:
                for _ in range(10):time.sleep(.05);o.poll()
            break
        time.sleep(.05)
finally:
    if p.poll() is None:
        p.terminate()
        try:p.wait(5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
    t.emit("process_exit",returncode=p.returncode,observer_attached=o is not None)
    t.close()
summary={"cli_status":result,"process_exit":p.returncode,"integrity":verify_chain(out/'trace.jsonl')}
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
