"""Validate all independent pretrained inference receipts and report timings."""
import json, math, os, sys
from pathlib import Path
from collections import defaultdict
from statistics import median

lock=json.loads(Path(sys.argv[1]).read_text())
receipts={}
for p in Path(sys.argv[2]).rglob("*.json"):
    r=json.loads(p.read_text())
    n=r["node"]; role=r["role"]
    assert r["schema"]=="neuralmesh-embedded-receipt-v1"
    assert role in lock and r["model"]==lock[role]
    assert n==f"{role}-{r['replica']}" and n not in receipts
    assert r["device"]=="cpu" and r["run_id"]==os.environ["GITHUB_RUN_ID"]
    assert r["commit"]==os.environ["GITHUB_SHA"]
    assert all(math.isfinite(r[k]) and r[k]>0 for k in ("load_ms","inference_ms"))
    assert r["accepted"] and r["checks"] and all(x is True for x in r["checks"].values()), n
    receipts[n]=r
assert set(receipts)=={f"{r}-{i}" for r in lock for i in range(4)}
summary={}
for role,m in lock.items():
    rows=[r for r in receipts.values() if r["role"]==role]
    summary[role]={"model":m["repo"],"revision":m["revision"],"weight_sha256":m["sha256"],"weight_bytes":m["bytes"],
                   "workers":len(rows),"checks_passed":sum(len(r["checks"]) for r in rows),
                   "median_load_ms":median(r["load_ms"] for r in rows),
                   "median_inference_ms":median(r["inference_ms"] for r in rows)}
out=Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
report={"schema":"neuralmesh-embedded-proof-v1","workers":len(receipts),"families":summary,"accepted":True,
        "scope":"CPU pretrained inference and task smoke tests; not collective reasoning or model training"}
(out/"metrics.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
