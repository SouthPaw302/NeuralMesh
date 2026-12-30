# Bounded typed routing and evidence verification
The existing chat, local arithmetic, Cortex, browser and GitHub runner paths are retained. Explicit owner typed operations are handled locally on the server before GitHub credentials or dispatch. No free-text routing inference is simulated.

POST the owner-authenticated evidence API with an explicit typed task:
```json
{"kind":"deterministic_task","operation":"sum_product","operands":[7,8,-1]}
```
The result contains a typed value and local execution timing. Request `{"kind":"routing_capabilities"}` to discover supported operations and truthful provider availability. Invalid or unsupported contracts fail closed. The owner research workspace provides both controls.

`semantic_agreement` accepts bounded supplied source IDs and two already-observed judgments. This is provisional agreement, not proof of source authenticity, model identity, factual correctness or authorization. Mismatches, unknown citations and malformed candidates are held; no automatic spending, network call or prompt transmission occurs. Cryptographic evidence is separately adjudicated by the pinned trust registry. Owner trust must be configured explicitly. The synthetic self-test does not provision trust.

Google Flash Lite and Helium were externally benchmarked as research candidates. No native access has yet been qualified. They are not production-selectable, silently invoked or advertised as active. Existing Cortex remains available. Do not send owner data to external models without authorized access and scope. Public workflow trace is anonymous aggregate metadata only; owner local-routing telemetry is visible only inside the owner session. Raw prompts, outputs, signed evidence, keys, private benchmark data and checkpoints do not enter the public trace.

Example contract details: integer operands bounded to ±10 million; common returns numeric exact integer or decimal where bounded, rational fractions as strings otherwise. Records and lists are bounded; invalid domain, unknown operations, prototype keys and arithmetic overflows reject. `argminmax` yields min then max (ties preserve first); `interval` uses half-open endpoints; `chain` returns the first broken one-based position or null; set union/difference results are ASCII sorted.
