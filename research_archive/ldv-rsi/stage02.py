"""Stage 02: actual local CPU model callbacks into the unmodified upstream RSI loop."""
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path

from fusion_harness.prompt_evolution import evolve_prompt, oracle_score

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "stage02"
OUT.mkdir(exist_ok=True)
calls = []
proc = subprocess.Popen(["node", "ldv-rsi-cpu.mjs"], cwd=ROOT / "embedded",
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

def receive():
    for line in proc.stdout:
        if line.startswith("LDV_JSON "):
            return json.loads(line[len("LDV_JSON "):])
        print(line.rstrip())
    raise RuntimeError("CPU model bridge terminated before receipt")

def generate(system, user, role):
    ident = len(calls)
    request = {"id": ident, "system": system, "user": user}
    proc.stdin.write(json.dumps(request) + "\n")
    proc.stdin.flush()
    result = receive()
    assert result["id"] == ident and result["tokens"] > 0
    assert isinstance(result["text"], str) and result["text"].strip()
    receipt = {"role": role, "request": request, **result}
    calls.append(receipt)
    with (OUT / "calls.jsonl").open("a") as f:
        f.write(json.dumps(receipt) + "\n")
    return result["text"]

def propose(incumbent, failures, lessons):
    candidate = generate(
        "You optimize a transcript compaction instruction. Output only the revised instruction.",
        "Current instruction: " + incumbent + "\nImprove preservation of exact task markers and pinned rules.",
        "proposer")
    return {"prompt": candidate, "rationale": "Raw local model proposal"}

def score(prompt, fixture):
    transcript = "\n".join(m["content"] for m in fixture["messages"])
    output = generate(prompt, transcript, "executor")
    return oracle_score([{"role": "system", "content": output}], fixture)

fixtures = []
for i in range(2):
    rule = f"Do not alter item {i}."
    marker = f"TASK_MARKER_{i}"
    fixtures.append({"name": f"cpu-smoke-{i}", "rules": [rule], "task_markers": [marker],
                     "messages": [{"role": "system", "content": "Pinned rules: " + rule},
                                  {"role": "user", "content": "Remember " + marker}]})
try:
    meta = receive()
    assert meta["ready"] and meta["device"] == "cpu"
    result = evolve_prompt("Summarize the transcript.", fixtures, propose, score,
                           rounds=1, trials=1, seed=42)
    assert len(calls) == 5 and len(result["rounds"]) == 1
    assert [c["role"] for c in calls].count("executor") == 4
    # Two fixture pairs cannot establish significance at alpha=.05.
    assert result["keeps"] == 0
    evidence = {"stage": 2, "qualification": "CPU integration smoke only",
                "runner": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA"),
                "platform": platform.platform(), "architecture": platform.machine(),
                "cpu_count": os.cpu_count(), "model": meta, "result": result,
                "model_calls": len(calls), "upstream": "3edd18b41dfdba274fb5a4bcb4856f4e01e90964",
                "call_log_sha256": hashlib.sha256((OUT / "calls.jsonl").read_bytes()).hexdigest()}
    (OUT / "report.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))
finally:
    proc.stdin.close()
    if proc.wait(timeout=30) != 0:
        raise RuntimeError("CPU bridge exited unsuccessfully")
