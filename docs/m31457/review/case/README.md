# TP-COUPLING-STABILITY

Partitioned ice-structure coupling stability — measured fixed-point spectral
radius vs the exact closed form.

| field | value |
|---|---|
| benchmark id | `tensorbench.ice.coupling_stability` |
| workload id | `coupling_stability_fixed_point` |
| case code | `TP-COUPLING-STABILITY` |
| version | 1.0.0 |
| owner | TensorPhysics |
| status | validated |
| verdict | **PASS** |

## 1. Problem

A partitioned ice-structure coupling with relaxation factor omega and mass ratio mu converges iff the spectral radius of the fixed-point iteration rho = |1 - omega (1 + mu)| is below 1; the measured iteration must reproduce the closed form and the critical mass ratio mu_c = (2 - omega)/omega.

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
| `mu` | 0.5 | - |
| `omega` | 1.0 | - |
| `dt` | 0.001 | s |
| `t_end` | 0.1 | s |
| `tol` | 1e-08 | - |
| `max_iter` | 100 | - |
| `m_s` | 1.0 | kg |
| `k_s` | 100.0 | N/m |
| `c_s` | 1.0 | N·s/m |
| `scheme` | tight_fixed | - |
| `omega_scan` | [0.5, 1.0] | - |

Tolerance: `rel_tol = 0.01` (relative error, dimensionless) on measured vs
analytical — declared in `case.json` (`tolerance`).

## 3. Reference values and their provenance

| quantity | value | unit | source | locator |
|---|---|---|---|---|
| spectral radius rho = \|1 - omega (1 + mu)\| at omega = 1, mu = 0.5 | 0.5 | - | Exact closed form for partitioned fixed-point coupling (see ice_structure/stability.py) | `compute_analytical_spectral_radius(); rho = \|1 - omega (1 + mu)\|` |
| critical mass ratio mu_c = (2 - omega)/omega at omega = 1 | 1.0 | - | Exact closed form (stability boundary rho = 1) | `compute_critical_mu(); mu_c = (2 - omega)/omega` |

The reference values are exact closed forms implemented in the TensorPhysics
package; they were re-checked independently in mission 31450 (hand derivation
of the 2-D iteration map from the solver equations plus a from-scratch
reimplementation that reproduces the measured numbers bit-for-bit), so no
reference correction was required.

## 4. Acceptance criteria (pre-declared)

| criterion | metric | comparator / threshold | measured rel. error | state |
|---|---|---|---|---|
| `rho_rel_error` | spectral_radius_rho_rel_error | <= 0.01 | 5.000e-05 | passed |
| `mu_c_rel_error` | critical_mass_ratio_mu_c_rel_error | <= 0.01 | 2.500e-05 | passed |

## 5. Reference vs measured

All numbers injected from `result.json` / `verdict.json` (zero hand-copy).

| quantity | reference | measured | relative error | tolerance | check |
|---|---|---|---|---|---|
| spectral radius rho (dimensionless) | 0.5 | 0.500025 | 5.000e-05 | 0.01 | PASS |
| critical mass ratio mu_c (dimensionless) | 1.0 | 0.999975 | 2.500e-05 | 0.01 | PASS |

Diagnostic only (not a verdict quantity):
`StabilityAnalyzer.find_critical_mu` bisects on "converged within
max_iter=100", which is stricter than `rho < 1`; it returns
0.903320 versus the closed form 1.0
(relative error 9.6680%)
— a finite-iteration artifact of that API, not a physics error.

## 6. Reproduce

```bash
python benchmarks/TP-COUPLING-STABILITY/run.py --mu 0.5 --omega 1.0 --dt 0.001 --t_end 0.1
```

Runtime: 3.6 s wall clock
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
| `figures/rho_vs_mu.png` | comparison curve: measured rho vs the closed form rho=\|1-omega(1+mu)\| over mu, with the rho=1 stability limit and the measured mu_c marked |
| `figures/stability_domain.png` | field map: measured spectral radius over the (mu, omega) domain, red contour rho=1, white dashed analytical mu_c=(2-omega)/omega |
| `figures/convergence_history.png` | convergence history of the coupling residual at the reference point (log scale); the asymptotic log-slope yields the rho estimate |

## 8. Limitations

1. `find_critical_mu` (convergence-based bisection) underestimates mu_c by
   ~9.7% at omega=1 because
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
| run id | `tp-coupling-stability-20261211T114258Z-75dba6e1` |
| implementation revision | `46fe3a3d9db3` |
| spec sha256 | `16c2872810e9579e26b567030a17431ca239da12f72cf72e3d552d2d686c5876` |
| criteria sha256 | `dcd806f0be100ca087c860bef5e46111e15a5e78fc905917e8ea3e53e7816912` |
| lineage | measured by mission 31447, independently reviewed by mission 31450 (`audit.json`), released as a benchmark case by mission 31454 |
