"""Bounded CPU qualification; no prompt promotion or autonomous actions."""
import hashlib,json,os,platform,subprocess,time,urllib.request
from pathlib import Path
role=os.environ["ROLE"]
out=Path("stage03")
out.mkdir(exist_ok=True)
server=Path(os.environ["LLAMA_SERVER"]).resolve()
model=Path(os.environ["MODEL_PATH"]).resolve()
def call(path,body=None,timeout=5):
    req=urllib.request.Request("http://127.0.0.1:8089"+path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        return json.load(r)
with (out/"server.log").open("w") as log:
    start=time.monotonic()
    proc=subprocess.Popen([str(server),"-m",str(model),"-ngl","0","-t","4","-c","2048","--host","127.0.0.1","--port","8089","-np","1"],stdout=log,stderr=subprocess.STDOUT)
    try:
        for _ in range(180):
            if proc.poll() is not None: raise RuntimeError("llama-server exited")
            try:
                if call("/health").get("status")=="ok": break
            except OSError: pass
            time.sleep(1)
        else: raise RuntimeError("server not ready")
        load_s=time.monotonic()-start
        if role=="executor":
            system="Compress the transcript into one short sentence. Preserve exact rule and marker."
            user="Rule: Never change the blue label. Task marker: TASK_MARKER_83. /no_think"
        else:
            system="Rewrite a transcript compaction instruction. Return only a concise revised instruction; preserve exact task markers and rules."
            user="Current: Summarize the transcript. Failure: exact rules and task markers were omitted. /no_think"
        prompt="<|im_start|>system\n"+system+"<|im_end|>\n<|im_start|>user\n"+user+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        t=time.monotonic()
        r=call("/completion",{"prompt":prompt,"n_predict":128,"temperature":0,"seed":42,"stop":["<|im_end|>","<|endoftext|>"],"cache_prompt":False},300)
        elapsed=time.monotonic()-t
        answer=r["content"].strip()
        timings=r.get("timings",{})
        generated=int(r.get("tokens_predicted",timings.get("predicted_n",0)))
        report={"role":role,"run":os.environ.get("GITHUB_RUN_ID"),"commit":os.environ.get("GITHUB_SHA"),"model":model.name,"model_sha256":os.environ["MODEL_SHA256"],"cpu":platform.machine(),"cpu_count":os.cpu_count(),"gpu_layers":0,"load_seconds":load_s,"inference_seconds":elapsed,"generated_tokens":generated,"tokens_per_second":generated/elapsed,"timings":timings,"answer":answer,"request":user}
        if role=="executor":
            report["exact_marker_retained"]="TASK_MARKER_83" in answer
            report["exact_rule_retained"]="Never change the blue label." in answer
        (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(report,indent=2))
        assert generated>0 and answer, "No generated answer"
        # Role quality is diagnostic; Stage 04 establishes baseline scores.
    finally:
        proc.terminate()
        try: proc.wait(timeout=15)
        except subprocess.TimeoutExpired: proc.kill();proc.wait()
