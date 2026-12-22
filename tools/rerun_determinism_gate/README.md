# Rerun Determinism Gate (p9033w3-n05)

A **stability gate for the capability evidence chain**.  Any execution evidence
used to grant or maintain a capability level must be stable under **K=5
independent reruns**; a flaky test is **auto-quarantined** and the level it
supports is **downgraded to `WITHHELD(UNSTABLE_TEST)`**.

Zero domain semantics: the gate operates on opaque JSON payloads and a pluggable
runner callable; every test identity is synthetic.

## Machine-verifiable criteria

| AC | criterion | how it is checked |
|---|---|---|
| AC1 | K=5 rerun consistency > 95% | deterministic tests reach 100%, flaky tests <= 80% |
| AC2 | flaky auto-quarantine accuracy = 100% | quarantine set == flaky set (0 FP, 0 FN) |
| AC3 | `WITHHELD(UNSTABLE_TEST)` downgrade accuracy = 100% | every flaky test downgraded, no deterministic test is |

## Layout

```
core.py        gate logic: run_gate, GateVerdict, QuarantineRegistry,
               build_gate_chain, validate_gate_chain (content-addressed)
synth.py       zero-domain-semantics synthetic test factories
cli.py         run the gate over a config -> gate_results.json + quarantine.json
make_figures.py  report figures (from the run artefact, zero hand-copy)
make_report.py   paper-grade report (markdown + JSON payload)
configs/synthetic.json  the synthetic suite (4 deterministic + 4 flaky)
tests/test_gate.py      pytest: AC1/AC2/AC3 + edge cases + tamper detection
```

## Usage

```bash
# run the gate over the synthetic suite
python3 -m tools.rerun_determinism_gate.cli run \
    --config tools/rerun_determinism_gate/configs/synthetic.json \
    --out runs/m34501 --mission-id 34501

# run the tests
python3 -m pytest tools/rerun_determinism_gate/tests -q
```

## Consistency metric

Each run is reduced to a *signature* (sha256 of the canonical JSON of the
payload in `exact` mode; a tolerance-bucketed payload in `tolerance` mode).
`consistency` = fraction of runs sharing the most-frequent signature.  With
K=5 the attainable values are {1.0, 0.8, 0.6, 0.4, 0.2}, so `> 0.95` is
equivalent to "all five reruns must agree".  A run that raises is signed
`ERROR::<type>: <msg>` and counts as a deviation.

## Design notes

* **Content-addressed** like the sibling chain in
  `backend/services/capability_governance/grading.py`; `validate_gate_chain`
  detects tamper and internally-inconsistent decisions.
* **Durable quarantine**: `QuarantineRegistry` persists to JSON; a flaky test is
  added, a deterministic rerun reinstates it.
* **Deterministic gate**: no wall-clock randomness; the flaky synthetic tests are
  *deterministically* flaky so the gate's own test suite is reproducible.
