# Rerun Determinism Gate for the Capability Evidence Chain (m34501)

**Campaign node** `p9033w3-n05-rerun-determinism-gate` · **mission** 34501 ·
**repo** TensorPlatform · **branch** agent/m34501

## 1. Case introduction (physical background)

The capability evidence chain is what *grants and maintains* a capability level
(`REAL / MOCK / STUB / WITHHELD / NOT_SUPPORTED`) for a solver endpoint.  Its
soundness rests on a single, often-unstated assumption: **the execution evidence
is reproducible.**  A *flaky* test -- one whose result is not stable under
independent reruns -- is a hole in that chain: it can grant a level the
algorithm does not actually hold, and the grant will silently evaporate on the
next run.

This node installs a **rerun determinism gate** on the evidence chain with one
physical rule:

> Any execution evidence used to grant or maintain a capability level must be
> stable under **K=5 independent reruns**.  A test whose reruns are not stable
> is *flaky*; it is **automatically quarantined** and the capability level it
> supports is **downgraded to `WITHHELD(UNSTABLE_TEST)`**.

The gate is **zero-domain-semantics**: it knows nothing about ships or physics.
It operates on opaque JSON payloads and a pluggable runner callable; every test
identity in this report is synthetic (`synth_det_*` / `synth_flaky_*`).

**Parameters** (from the run artefact, not hand-written):

| parameter | value |
|---|---|
| independent reruns K | 5 |
| consistency threshold | 0.95 (gate passes iff consistency > 95%) |
| signature mode | exact |
| prior (granted) level | REAL |
| suite size | 8 (4 deterministic + 4 flaky) |

## 2. Method (how it was done)

**Consistency metric.**  Each of the K runs is reduced to a *signature* (sha256
of the canonical JSON of the payload in `exact` mode; a tolerance-bucketed
payload in `tolerance` mode).  `consistency` is the fraction of runs sharing the
most-frequent signature (the *mode*).  With K=5 the attainable values are
{1.0, 0.8, 0.6, 0.4, 0.2}, so the `> 0.95` threshold is equivalent to
"all five reruns must agree" -- the strict, physically meaningful reading of a
*determinism* gate.  A run that raises is signed `ERROR::<type>: <msg>` and
counts as a deviation from any passing run.

**Decision + quarantine + downgrade.**  `deterministic = consistency > threshold`.
Deterministic evidence keeps its level and is *reinstated* (removed from the
quarantine if it was there).  Flaky evidence is added to a **durable quarantine
registry** (JSON, content-persisted) and its level is set to
`WITHHELD(UNSTABLE_TEST)`; `downgraded` is true only when a real prior level
existed.

**Evidence-chain artefact.**  Each verdict is content-addressed (`gate_digest` =
sha256 of the canonical JSON without that field), exactly like the sibling chain
in `backend/services/capability_governance/grading.py`; `validate_gate_chain`
detects any tamper and any internally-inconsistent decision.

**Synthetic suite (reproducible flakiness).**  The flaky factories use *no*
wall-clock randomness -- they are *deterministically flaky* (a run counter or a
fixed-seed RNG advanced by the run index).  This is what lets the gate's own
test suite be reproducible while still exercising genuine instability.

**Toolchain.**  Python 3.11.6, pytest 9.2.0, matplotlib 3.10.8.  Module:
`tools/rerun_determinism_gate/` (core, synth, cli, make_figures, make_report,
tests).

## 3. Computed results (injected from `runs/m34501/gate_results.json`)

Per-test gate decision:

| test_id | K=5 consistency | deterministic | quarantined | prior level | decided level | downgraded |
|---|---|---|---|---|---|---|
| synth_det_scalar | 100% | yes | no | REAL | REAL | no |
| synth_det_vector | 100% | yes | no | REAL | REAL | no |
| synth_det_nested | 100% | yes | no | REAL | REAL | no |
| synth_det_zero | 100% | yes | no | REAL | REAL | no |
| synth_flaky_counter2 | 60% | no | yes | REAL | WITHHELD(UNSTABLE_TEST) | yes |
| synth_flaky_counter3 | 80% | no | yes | REAL | WITHHELD(UNSTABLE_TEST) | yes |
| synth_flaky_seed | 20% | no | yes | REAL | WITHHELD(UNSTABLE_TEST) | yes |
| synth_flaky_raise2 | 60% | no | yes | REAL | WITHHELD(UNSTABLE_TEST) | yes |

**Acceptance criteria (machine-computed):**

| AC | criterion | measured | threshold | pass |
|---|---|---|---|---|
| AC1 | K=5 rerun consistency | det min = 100%, flaky max = 80% | > 95% (det) / <= 95% (flaky) | **True** |
| AC2 | flaky auto-quarantine accuracy | 8/8 correct (FP=0, FN=0) | 100% | **True** |
| AC3 | WITHHELD(UNSTABLE_TEST) downgrade accuracy | 4/4 flaky downgraded, 4/4 det maintained | 100% | **True** |
| — | evidence-chain integrity (tamper detect) | all chains valid | all valid | **True** |

**Overall gate verdict: `PASS`** (AC1 ∧ AC2 ∧ AC3 ∧ chain-integrity).

## 4. Result figures

* **Figure 1** -- per-test K=5 run trajectories.  Deterministic tests are flat
  lines (green); flaky tests vary (red).  The visual signature of instability.
* **Figure 2** -- per-test consistency vs the 95% gate threshold.  Bars above
  the dashed line are maintained; bars below are quarantined and downgraded to
  `WITHHELD(UNSTABLE_TEST)`.

## 5. Caveats / limitations

* **In-process reruns.**  The gate calls the runner K times in one process.  For
  production use against a real solver, *subprocess* isolation per rerun is
  recommended to rule out shared-state masking; the gate logic is
  process-agnostic (the runner is injectable), so this is a deployment choice,
  not a logic gap.
* **K=5 makes the 95% threshold strict.**  With K=5, "consistency > 95%" is
  equivalent to "all five agree".  Low-probability flakiness (e.g. 1-in-1000)
  may need K >> 5 to be caught with high confidence; the threshold and K are
  both configurable.
* **Synthetic ground truth.**  The flaky tests are *deterministically* flaky so
  the suite is reproducible; real flaky tests are stochastic and a single K=5
  pass is a lower bound on detection, not a proof of stability.
* **Tolerance mode** is an extension (numeric bucketing to significant digits);
  the AC verification uses the strict `exact` mode.

## 6. Error judgement (key quantities vs baseline)

This is a *gate/mechanism*, not a physics computation, so there is no external
experimental baseline; the baseline is the **known synthetic ground-truth
labels** (which tests are deterministic vs flaky by construction).  Against
that baseline:

| quantity | value | < 3%? |
|---|---|---|
| AC1 deterministic-test consistency | 100% (all 5/5) | n/a (target is >95%, met) |
| AC1 flaky-test consistency | 80% (all <= 80%) | n/a (correctly below 95%) |
| AC2 quarantine misclassification | 0/8 = 0% error | **yes (0.0% < 3%)** |
| AC3 downgrade misclassification | 0/8 = 0.0% error | **yes (0.0% < 3%)** |
| chain-integrity tamper detection | 100% of tampered chains rejected | **yes (0.0% < 3%)** |

**Explicit answer:** the gate's classification error against the known ground
truth is **0.0%**, which is **< 3%** for every measurable quantity.  No
experimental baseline exists because the object under test is a deterministic
software gate, not a physical observable; the synthetic labels are the
authoritative reference by construction.
