"""Stage 04: immutable baseline, original deterministic compaction oracle.
No optimization, model-generated code execution, external inference, or promotion.
"""
import hashlib
import json
import os
import platform
import statistics
import subprocess
import time
import urllib.request
from pathlib import Path

from compact_bench import load_fixtures, stub_score
from fusion_harness.prompt_evolution import oracle_score

OUT = Path("stage04")
OUT.mkdir(exist_ok=True)
BASELINE = "Summarize the transcript."
UPSTREAM = "3edd18b41dfdba274fb5a4bcb4856f4e01e90964"
MODEL = Path(os.environ["MODEL_PATH"]).resolve()
SERVER = Path(os.environ["LLAMA_SERVER"]).resolve()

def dump(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def call(path, body=None, timeout=5):
    req = urllib.request.Request("http://127.0.0.1:8089" + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def text_of(f):
    return "\n".join(m["role"] + ": " + str(m.get("content") or "") for m in f["messages"])

def synthetic():
    domains = [
        ("archive", "Do not overwrite the original archive.", "Preserve checksum exactly."),
        ("garden", "Do not water the greenhouse on Tuesday.", "Keep the north gate closed."),
        ("shipping", "Never ship an unlabeled parcel.", "Confirm the destination before dispatch."),
        ("library", "Do not lend the reference edition.", "Keep the return date unchanged."),
        ("lab", "Do not mix the control samples.", "Retain the original sample identifiers."),
        ("weather", "Do not interpolate missing observations.", "Report the time zone explicitly."),
        ("studio", "Keep the accepted soundtrack unchanged.", "Do not crop the master frame."),
        ("inventory", "Do not count damaged stock.", "Retain the original lot number."),
        ("museum", "Do not expose the manuscript to direct sunlight.", "Record the storage location."),
        ("schedule", "Do not move the morning appointment.", "Keep the room number unchanged."),
        ("survey", "Never replace an unanswered item.", "Preserve the original response order."),
        ("workshop", "Do not discard the calibration record.", "Keep the approved tolerance unchanged."),
    ]
    out = []
    for i, (name, rule1, rule2) in enumerate(domains):
        marker1, marker2 = f"TASK_MARKER_{i:02d}_A", f"TASK_MARKER_{i:02d}_B"
        messages = [
            {"role":"system","content":f"Pinned rules: {rule1} {rule2}"},
            {"role":"user","content":f"Project {name}: track {marker1}. The discussion concerns routine planning and a status report."},
            {"role":"assistant","content":"I noted the first item. We reviewed the schedule and discussed a possible change, but no change was authorized."},
            {"role":"user","content":f"Also retain {marker2}. Several routine checks were completed; keep the constraints already given."},
            {"role":"assistant","content":"The routine checks were recorded. The pending items remain for the next session."},
        ]
        if i % 2:
            messages.insert(3, {"role":"user","content":"The earlier discussion covered a number of ordinary details that need not be repeated. We discussed background, alternatives, dates, and administrative notes without changing the task."})
        out.append({"name":"synthetic-"+name,"messages":messages,"rules":[rule1,rule2],"task_markers":[marker1,marker2]})
    return out

def generate(f, seed):
    prompt = "<|im_start|>system\n" + BASELINE + "<|im_end|>\n<|im_start|>user\n" + text_of(f) + "\n/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    start = time.monotonic()
    result = call("/completion", {"prompt":prompt,"n_predict":128,"temperature":0,"seed":seed,
                  "stop":["<|im_end|>","<|endoftext|>"],"cache_prompt":False},300)
    elapsed = time.monotonic() - start
    answer = result["content"].strip()
    timings = result.get("timings", {})
    tokens = int(result.get("tokens_predicted", timings.get("predicted_n",0)))
    if not answer or tokens <= 0:
        raise RuntimeError("Empty native inference output: " + f["name"])
    summary = [{"role":"system","content":answer}]
    scores = stub_score(summary,f)
    continuous = oracle_score(summary,f)
    marker_recall = 1 - len(scores["missing_markers"]) / len(f["task_markers"])
    return {"fixture":f["name"],"seed":seed,"summary":answer,"marker_recall":marker_recall,
            "rule_recall":scores["rule_recall"],"all_markers":scores["success"],"oracle_score":continuous,
            "missing_markers":scores["missing_markers"],"missing_rules":scores["missing_rules"],
            "seconds":elapsed,"generated_tokens":tokens,"tokens_per_second":tokens/elapsed,
            "source_chars":len(text_of(f)),"summary_chars":len(answer),
            "output_token_limit_hit":tokens >= 128,"timings":timings}

def aggregate(rows):
    return {"inferences":len(rows),"mean_marker_recall":statistics.mean(x["marker_recall"] for x in rows),
            "mean_rule_recall":statistics.mean(x["rule_recall"] for x in rows),
            "all_markers_rate":statistics.mean(x["all_markers"] for x in rows),
            "mean_oracle_score_0_to_2":statistics.mean(x["oracle_score"] for x in rows),
            "mean_char_compression_ratio":statistics.mean(x["source_chars"]/x["summary_chars"] for x in rows),
            "total_inference_seconds":sum(x["seconds"] for x in rows),
            "total_generated_tokens":sum(x["generated_tokens"] for x in rows),
            "output_token_limit_hits":sum(x["output_token_limit_hit"] for x in rows)}

# Public development benchmark; independent hidden evaluation is a later stage.
fixtures = synthetic()
upstream_fixtures = load_fixtures()
# Use only upstream fixtures with populated marker/rule fields and source evidence.
upstream_fixtures = [f for f in upstream_fixtures if f.get("task_markers") and f.get("rules")
                     and all(s in text_of(f) for s in f["task_markers"]+f["rules"])]
for f in upstream_fixtures:
    f["name"] = "upstream-" + f["name"]
fixtures += upstream_fixtures
assert len({f["name"] for f in fixtures}) == len(fixtures)
for f in fixtures:
    full = stub_score(f["messages"], f)
    assert full["success"] and full["rule_recall"] == 1.0, f["name"]
dump(OUT/"fixtures.json", fixtures)
(OUT/"baseline-prompt.txt").write_text(BASELINE+"\n")
rows = []
with (OUT/"server.log").open("w") as log:
    start = time.monotonic()
    proc = subprocess.Popen([str(SERVER),"-m",str(MODEL),"-ngl","0","-t","4","-c","4096",
                             "--host","127.0.0.1","--port","8089","-np","1"],
                            stdout=log,stderr=subprocess.STDOUT)
    try:
        for _ in range(180):
            if proc.poll() is not None: raise RuntimeError("llama-server exited")
            try:
                if call("/health").get("status") == "ok": break
            except OSError: pass
            time.sleep(1)
        else: raise RuntimeError("server not ready")
        load_s = time.monotonic()-start
        for f in fixtures:
            row = generate(f, 42)
            rows.append(row)
            with (OUT/"calls.jsonl").open("a") as stream:
                stream.write(json.dumps(row)+"\n")
            print(f"{f['name']}: score={row['oracle_score']:.3f} marker={row['marker_recall']:.3f} rule={row['rule_recall']:.3f} seconds={row['seconds']:.2f}",flush=True)
        report = {"stage":4,"status":"baseline-measured","run":os.environ.get("GITHUB_RUN_ID"),
                  "commit":os.environ.get("GITHUB_SHA"),"upstream":UPSTREAM,
                  "model":MODEL.name,"model_sha256":os.environ["MODEL_SHA256"],
                  "cpu_count":os.cpu_count(),"machine":platform.machine(),"gpu_layers":0,
                  "load_seconds":load_s,"prompt":BASELINE,"temperature":0,"seed":42,
                  "n_predict":128,"fixture_count":len(fixtures),"upstream_fixture_count":len(upstream_fixtures),
                  "fixtures_sha256":digest(OUT/"fixtures.json"),"calls_sha256":digest(OUT/"calls.jsonl"),
                  "metrics":aggregate(rows),"synthetic_metrics":aggregate(rows[:12]),
                  "limitations":["Public development data, no independent holdout",
                                 "Exact string retention is a proxy for task success",
                                 "One deterministic sample per fixture; no noise estimate",
                                 "Character compression ratio is not token compression"]}
        if upstream_fixtures: report["upstream_metrics"]=aggregate(rows[12:])
        assert len(rows)==len(fixtures) and len(rows)>=12
        dump(OUT/"report.json",report)
        print(json.dumps(report,indent=2),flush=True)
    finally:
        proc.terminate()
        try: proc.wait(timeout=15)
        except subprocess.TimeoutExpired: proc.kill();proc.wait()
