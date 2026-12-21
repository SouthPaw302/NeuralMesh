"""Verify saved real mixed run; independent checks of deterministic calculations."""
import hashlib, json, re
from pathlib import Path
from protocol import verify
root=Path(__file__).resolve().parent
plan=json.loads((root/"mixed-plan.json").read_text())
proof=json.loads((root/"mixed-evidence.json").read_text())
checked=verify(plan,proof["ledger"],3)
assert checked==proof["verification"]
assert proof["counts"]=={"done":5,"rejected":0,"blocked":0,"skipped":0}
r=checked["results"];t=r["model"]["text"]
words=re.findall(r"[a-zA-Z0-9]+",t.lower())
assert r["model-stats"]=={"characters":len(t),"words":len(words),"unique_words":len(set(words))}
assert r["model-digest"]["sha256"]==hashlib.sha256(t.encode()).hexdigest()
assert r["base-math"]=={"sum":7,"min":3,"max":4,"count":2}
assert r["final-tally"]=={"sum":7+len(words),"min":min(7,len(words)),"max":max(7,len(words)),"count":2}
print("Saved mixed run: hash chain, request bindings and independent downstream checks passed.")
