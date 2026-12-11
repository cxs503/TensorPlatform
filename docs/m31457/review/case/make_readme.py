#!/usr/bin/env python3
"""Regenerate README.md of the TP-COUPLING-STABILITY benchmark case.

Every number in the README is injected from the machine-readable artifacts
(spec.json / case.json / result.json / verdict.json) -- zero hand-copy.
Run after run.py:

    python benchmarks/TP-COUPLING-STABILITY/make_readme.py
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

spec = json.loads((HERE / "spec.json").read_text())
case = json.loads((HERE / "case.json").read_text())
result = json.loads((HERE / "result.json").read_text())
verdict = json.loads((HERE / "verdict.json").read_text())

metrics = {m["name"]: m for m in result["metrics"]}
rho = metrics["spectral_radius_rho"]
muc = metrics["critical_mass_ratio_mu_c"]
rho_ref = metrics["spectral_radius_rho_reference"]
muc_ref = metrics["critical_mass_ratio_mu_c_reference"]
diag = metrics["find_critical_mu_convergence_based"]
rho_err = metrics["spectral_radius_rho_rel_error"]
muc_err = metrics["critical_mass_ratio_mu_c_rel_error"]
scan = json.loads((HERE / "results.json").read_text())["omega_scan"]
crit = {c["criterion_id"]: c for c in result["acceptance"]["criteria"]}
p = result["workload"]["configuration"]
ref_list = case["ref"]
rel_tol = case["tolerance"]["rel_tol"]

param_rows = "\n".join(
    f"| `{k}` | {v} | {'s' if k in ('dt', 't_end') else ('kg' if k == 'm_s' else ('N/m' if k == 'k_s' else ('N·s/m' if k == 'c_s' else '-')))} |"
    for k, v in p.items()
)

def _esc(x) -> str:
    """Escape markdown table separators inside a cell."""
    return str(x).replace("|", "\\|")


ref_rows = "\n".join(
    f"| {_esc(r['quantity'])} | {r['value']} | {r['unit']} | {_esc(r['source'])} | "
    f"`{_esc(r['locator'])}` |"
    for r in ref_list
)

scan_rows = "\n".join(
    f"| {s['omega']} | {s['rho_measured']:.6f} | {s['rho_analytical']:.6f} | "
    f"{s['rel_error']:.4%} | {s['iterations']} | "
    f"{'yes' if s['estimator_valid'] else 'no (degenerate estimator)'} |"
    for s in scan
)

crit_rows = "\n".join(
    f"| `{c['criterion_id']}` | {c['metric']} | {c['comparator']} "
    f"{c['threshold']} | {c['value']:.3e} | {c['state']} |"
    for c in result["acceptance"]["criteria"]
)

readme = f"""# TP-COUPLING-STABILITY

Partitioned ice-structure coupling stability — measured fixed-point spectral
radius vs the exact closed form.

| field | value |
|---|---|
| benchmark id | `{spec['benchmark']['benchmark_id']}` |
| workload id | `{spec['workload']['workload_id']}` |
| case code | `{case['code']}` |
| version | {spec['benchmark']['version']} |
| owner | {spec['benchmark']['owner']} |
| status | {spec['benchmark']['status']} |
| verdict | **{verdict['verdict']}** |

## 1. Problem

{spec['benchmark']['physics']}

Stability of the partitioned (loose) ice-structure coupling is governed by the
spectral radius of the fixed-point iteration,

    rho = |1 - omega (1 + mu)|          (exact closed form, dimensionless)

with relaxation factor `omega` (dimensionless) and added mass ratio
`mu = m_a/m_s` (dimensionless). The iteration converges iff `rho < 1`, i.e.

    mu < mu_c = (2 - omega)/omega

The benchmark measures `rho` **from the shipped solver** (residual-ratio
estimator on the `tight_fixed` partitioned iteration) and compares it with the
closed form; it then measures `mu_c` by bisecting on the measured `rho = 1`
crossing, i.e. a direct measurement of the stated physics.

## 2. Parameters

| parameter | value | unit |
|---|---|---|
{param_rows}

Tolerance: `rel_tol = {rel_tol}` (relative error, dimensionless) on measured vs
analytical — declared in `case.json` (`tolerance`).

## 3. Reference values and their provenance

| quantity | value | unit | source | locator |
|---|---|---|---|---|
{ref_rows}

The reference values are exact closed forms implemented in the TensorPhysics
package; they were re-checked independently in mission 31450 (hand derivation
of the 2-D iteration map from the solver equations plus a from-scratch
reimplementation that reproduces the measured numbers bit-for-bit), so no
reference correction was required.

## 4. Acceptance criteria (pre-declared)

| criterion | metric | comparator / threshold | measured rel. error | state |
|---|---|---|---|---|
{crit_rows}

## 5. Reference vs measured

All numbers injected from `result.json` / `verdict.json` (zero hand-copy).

| quantity | reference | measured | relative error | tolerance | check |
|---|---|---|---|---|---|
| spectral radius rho (dimensionless) | {rho_ref['value']} | {rho['value']:.6f} | {rho_err['value']:.3e} | {rel_tol} | {'PASS' if crit['rho_rel_error']['passed'] else 'FAIL'} |
| critical mass ratio mu_c (dimensionless) | {muc_ref['value']} | {muc['value']:.6f} | {muc_err['value']:.3e} | {rel_tol} | {'PASS' if crit['mu_c_rel_error']['passed'] else 'FAIL'} |

Diagnostic only (not a verdict quantity):
`StabilityAnalyzer.find_critical_mu` bisects on "converged within
max_iter={p['max_iter']}", which is stricter than `rho < 1`; it returns
{diag['value']:.6f} versus the closed form {muc_ref['value']}
(relative error {abs(diag['value'] - muc_ref['value']) / muc_ref['value']:.4%})
— a finite-iteration artifact of that API, not a physics error.

## 6. Reproduce

```bash
{verdict['repro_cmd']}
```

Runtime: {result['execution']['duration_seconds']:.1f} s wall clock
(`execution.duration_seconds` in `result.json`; the figure step dominates).
The run writes `result.json` (TensorBench benchmark-result contract),
`results.json` (extended run log), `verdict.json` (PASS/FAIL summary) and the
three figures.

Contract check of the emitted result (independent of the run script):

```bash
python -c "import json,jsonschema;jsonschema.validate(json.load(open('benchmarks/TP-COUPLING-STABILITY/result.json')),json.load(open('/root/tensor-ecosystem/TensorBench/schemas/benchmark-result.schema.json')));print('result.json valid')"
```

## 7. Figures

| file | content |
|---|---|
| `figures/rho_vs_mu.png` | comparison curve: measured rho vs the closed form rho=\\|1-omega(1+mu)\\| over mu, with the rho=1 stability limit and the measured mu_c marked |
| `figures/stability_domain.png` | field map: measured spectral radius over the (mu, omega) domain, red contour rho=1, white dashed analytical mu_c=(2-omega)/omega |
| `figures/convergence_history.png` | convergence history of the coupling residual at the reference point (log scale); the asymptotic log-slope yields the rho estimate |

## 8. Limitations

1. `find_critical_mu` (convergence-based bisection) underestimates mu_c by
   ~{abs(diag['value'] - muc_ref['value']) / muc_ref['value']:.1%} at omega=1 because
   "converged within max_iter" is stricter than "rho < 1" — a solver-API
   limitation, not a physics error. It is reported as a diagnostic only.
2. The residual-ratio estimator degenerates when the iteration converges in
   fewer than 3 sub-iterations (fast-converging regimes such as omega=0.5);
   such sweep points are flagged `estimator_valid=false` and excluded from
   the verdict.
3. Scope: a 1-DOF added-mass instability mechanism for partitioned coupling.
   Multi-DOF structures, Aitken/dynamic relaxation and real ice constitutive
   models are out of scope.
4. Comparability was not exercised in this round (single implementation, no
   cross-repo baseline); `validation.comparability` is recorded as
   `not_checked` rather than claimed.

## 9. Provenance

| item | value |
|---|---|
| run id | `{result['run_id']}` |
| implementation revision | `{result['implementation']['revision']}` |
| spec sha256 | `{result['provenance']['spec_sha256']}` |
| criteria sha256 | `{result['provenance']['criteria_sha256']}` |
| lineage | measured by mission {verdict['lineage']['measured_by']}, independently reviewed by mission {verdict['lineage']['reviewed_by']} (`audit.json`), released as a benchmark case by mission {verdict['lineage']['released_by']} |
"""

(HERE / "README.md").write_text(readme)
print(f"wrote {HERE / 'README.md'} ({len(readme)} chars)")
