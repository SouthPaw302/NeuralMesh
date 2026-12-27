# GS11–GS20 — Deterministic route and verifier isolation

Same pinned GS01–GS10 runtime and model artifacts; no new training, runtimes or transport. Native checkpoint GS10 restored, new branch work descends from a4057dd. This is the planned follow-up, not a change to the original holdout or its failed scientific gate.

**GS11** restore verified native checkpoint. **GS12** verify pinned weights and same backend. **GS13** explicit queue admission, single slot per model, active HTTP inference interval, verification and cold-load timers. **GS14** direct typed deterministic simplex (0 LLM calls), semantics separately provisional. **GS15** new 12-case semantic calibration, freeze per-role reliability and cost policy. **GS16** matched control policies, **GS17** claim/replay and wrong rehashed flag tests. **GS18** preregister new cases, **GS19** fresh blind benchmark, **GS20** native qualification, evidence and decision.

## Controls
1. Cortex alone (unverified).
2. Cortex + independent deterministic verifier (hard domains; semantic schema-only, explicitly not factual proof).
3. Direct deterministic router + Cortex/structural gate on semantic cases. Isolates direct routing from topology.
4. Flat independent review: typed hard computation; on semantic cases a small solver and independent Cortex judgment (no decomposition/triangle). Same model families, retry ceiling.
5. Fixed geometric triangles + direct deterministic route.
6. Adaptive geometric triangles + direct deterministic route.

For hard tasks, native typed operation or record mapping is supplied with the task, not inferred from arbitrary prose; direct solver uses the whitelisted operation, independent checker uses existing bounded AST/test predicates. No LLM falsifier or readout model call. For semantics, independent Cortex labeler sees only original evidence and never solver output. Label agreement and citation IDs are required, but this is **provisional semantic support**, not symbolic truth. No model can self-certify an open claim. Cortex virtual readout copies exact gate-approved response; no extra inference for copying. The flat control tests whether the graph adds value beyond this review. No new learned layers.

## Telemetry
Global capacity two, per-model queue one. Timer before admission to slot grant = queue_wait_ms; slot granted to loaded model = cold_load_ms; ready to completed local streaming request = active_inference_ms (includes prompt eval, decoding and HTTP overhead; not pure kernel time); separate verification_ms for hard or semantic gate. Wall time includes other overhead and message journal. Four simultaneous real requests to one worker demonstrate queue measurement separately. Warm/cold effects and per-domain metrics recorded.

## Experiment
12 new authored semantic calibration cases, 12 new typed hard + 12 semantic holdouts. Independent gold files; runtime opens only calibration truth, never holdout truth. Six paired policies, 144 trials. Fixed total generated-token ceiling 240 and max two retries; measured actual input/output separately. Gates in preregistration.json: adaptive must match/beat Cortex+verifier accuracy and abstentions, no excess wrong releases, competitive (<=110%) median active latency and total token cost. Stronger direct-route and flat-review controls identify whether topology itself helps. Prior GS01–GS10 answers not reused for tuning. Hold all production changes even if eligible.

## Run (from research_archive/geometric_swarm/gs11_20)
```sh
python -m unittest -v test_protocol.py
python run.py --cache /path/model-cache --lock ../model-lock.json --out /fresh/evidence
python evaluate.py --out /fresh/evidence
```
Model artifacts from parent prepare_models.py, exact pinned versions. Results are narrow authored pilot, not general proof of superiority.
