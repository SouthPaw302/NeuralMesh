"""Repeated matched-prompt CPU model inference with original N02 adapter."""
import argparse,json,statistics,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("bundle",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    results=[]
    for _ in range(3):
        r=subprocess.run(["node",str(ROOT/"n02/model_worker.mjs"),str(a.bundle.resolve()),str(ROOT/"n02/model-matched.json")],timeout=90,check=True,capture_output=True,text=True)
        x=json.loads(r.stdout)
        if x["status"]!="done":raise RuntimeError("model failed")
        results.append(x)
    fields=("model_load_ms","inference_ms","elapsed_ms","peak_rss_kib")
    report={"runs":results,"medians":{k:statistics.median(x[k] for x in results) for k in fields},"identical_output":len({x["result"]["text"] for x in results})==1,"strict_exact_answer_5":sum(x["result"]["text"].strip()=="5" for x in results)}
    a.out.write_text(json.dumps(report,indent=2))
