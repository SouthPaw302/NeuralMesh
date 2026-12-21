# NEXUS N03 — common message protocol (NEXUS/1)
2026-12-21 | user-directed finite sandbox toolkit.
Reuses N02 deterministic process workers and the N01/N02 verified neural worker.
No ALCHUL data, external services, new model acquisition, or GitHub-hosted
runner jobs used for the N03 experiment.

## Design
The operator specifies a bounded task graph (JSON array, maximum 16 tasks,
one neural generation, 1–4 deterministic processes). A task has id/kind/payload.
A reference object {"$ref":{"task":"source","path":["result_field"]}} passes
data from a completed upstream worker result. References are typed JSON values,
not instructions. Task graph validation rejects missing endpoints, cycles,
duplicates and unsupported worker kinds. Coordinator executes finite waves,
checking payload sizes and limiting reference expansion before copying.
Failed or unavailable dependencies cause explicit skips; no retries or
model-directed task creation. The neural adapter requires an explicitly
supplied trusted model bundle and uses a 90-second subprocess timeout.

All messages are coordinator mediated. There is no direct peer transport,
autonomous discovery, external messaging, or background activity. The common
envelope includes protocol version, run ID, sequence, message ID, correlation
ID, sender/recipient, type, body, previous SHA-256 and current SHA-256.
Message types: batch.start, task.request, task.result, task.skipped, batch.finish.

The verifier reconstructs references from earlier results and checks request
bindings, identity, receipt digests, ordering, justified skips and terminal
counts. Hash chaining detects alterations relative to a trusted checkpoint;
it is not a signature, does not prove sender identity against malicious code,
and cannot independently prove computational correctness. The bounded test
fixture checks deterministic results against independent expected values.

## Reproduction
From this directory, Python 3.10+:

    python test_protocol.py > deterministic-evidence.json
    python check_mixed.py

To re-execute the model example, use an explicit trusted N01 bundle, Node 24 on
Linux x86_64. This rewrites the local evidence; retain the committed proof.

    timeout 100 python protocol.py mixed-plan.json --workers 3 --bundle /path/to/nexus-model > mixed-evidence.json
    python check_mixed.py

No remote model loading or external inference. Model output remains data.

## Results
10/10 tests passed: graph validation, missing model handling, failure
propagation, malformed graph rejection, tampering and rehashed inconsistent
request/receipt rejection. The deterministic qualification plan has eight tasks:
five completed, one invalid input rejected, two dependent/reference tasks
skipped. Its sixteen-message ledger verified.

Real mixed run: five completed, zero blocked/rejected/skipped; three ordered
execution waves; 12 messages, ledger verified; total elapsed 9176.69 ms.
SmolLM2-135M generated "A triangle has three angles." The text-statistics
worker reported 28 characters, five words and five unique words. The digest
worker hashed the exact generated text. The arithmetic worker independently
computed 3+4=7, and a downstream worker used the word count 5 plus 7 to return
12. Independent downstream checks passed. This is deterministic composition
of one model response, not emergent collective intelligence or a benchmark
of broad reasoning quality.

Evidence files: deterministic-evidence.json, mixed-evidence.json, mixed-plan.json.
No large model weights or private vault pointers committed.

## Next
N04: scope-aware searchable memory with externalized, explicit user-owned
snapshots, selective retrieval and evaluation. A semantic embedding model is
not yet integrated. Fresh conversation restoration remains N09.
