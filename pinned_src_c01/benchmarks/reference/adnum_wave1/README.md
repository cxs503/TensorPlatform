# TensorDiff R1 — Automatic differentiation inside traditional solvers

Scope: [TensorPlatform #1405](https://github.com/cxs503/TensorPlatform/issues/1405), ADNUM-01–03. Independent reference benchmark, not production solver qualification. No model training, PINN, or learned surrogates.

## Reproduce

Requires Python, NumPy, SciPy and PyTorch with torch.func support. Tested in Python 3.13.5, torch 2.10.0+cpu, SciPy 1.17.0, NumPy 2.3.5, x86_64 CPU, single thread, FP64.

```sh
cd benchmarks/reference/adnum_wave1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python benchmark.py evidence.json
python sensitivity.py
python memory_probe.py
python verify.py
```

The scripts write raw JSON locally. Each of 72 main configurations and 24 supplementary configurations is warmed up once, then timed five times. The local original run executed 480 solves (420 converged, 60 not converged) plus eight cold-process RSS probes. The derivative checks and successful-path solution-equivalence assertions passed. The scripts here have been read back from the branch and their blob hashes checked against the local executed files. Source SHA-256 of benchmark.py: 15c304ace0ba55ec40fba194baaeaeac18759000de8125997e4752835e088446.

## Reference problems

- P1 nonlinear elastic bar, W(e)=e²/2+alpha e⁴/4. Element-local stress/tangent via AD. Manufactured continuous solution u=sin(pi*x), independently derived source; five-point Gauss load integration.
- Conservative centered discretization of nonlinear diffusion -d[(1+alpha u²)du/dx]/dx=f. Same manufactured continuous solution and independent source. Sparse tridiagonal Jacobian via analytic, three-color FD, or three-color JVP. GMRES uses the same frozen-coefficient sparse LU preconditioner; analytic JVP reference uses explicit sparse matrix multiplication, not a strictly matrix-free baseline.
- n=31,63,127; FEM alpha=0.1,1; diffusion alpha=1,10; zero initial state and homogeneous boundaries. RMS residual <1e-8; outer iteration cap 150. Identical backtracking rule; GMRES rtol=1e-7, atol=1e-10, restart=30, maxiter=10.
- Main timings are nonlinear solve phase (exclude problem setup). Five repeats, median. Cold RSS probes are one sample/configuration and exclude GMRES and preconditioner.

## Measured results, first local execution

| Derivative check, worst across respective six problem configurations | FEM | diffusion |
|---|---:|---:|
| colored AD vs analytic Jacobian |9.60e-17|0|
| colored FD vs analytic Jacobian |8.72e-8|3.25e-11|
| AD-JVP vs analytic matrix product |6.17e-16|3.94e-15|
| normalized JVP/VJP inner-product error |2.22e-14|2.36e-14|
| energy AD tangent vs analytic |1.08e-16|N/A|

Manufactured solution relative L2 errors at n=31,63,127: FEM alpha=1: 6.57139e-4,1.64419e-4,4.11135e-5; diffusion alpha=10: 1.18554e-3,2.94887e-4,7.36306e-5. Approximately second order, independent of consistent derivative backend.

### FEM n=127, alpha=1, all converged

| Backend | Newton steps | Median ms | Derivative/assembly stage median ms |
|---|---:|---:|---:|
|analytic|7|3.050|1.328|
|frozen|27|11.997|5.010|
|FD colored|7|4.729|2.841|
|AD colored|7|27.466|25.647|
|local energy AD|7|9.199|7.351|

Local energy AD vs frozen: 74.1% fewer iterations, 23.3% lower solve time. Vs correct analytic tangent: identical iteration count, 3.02x solve time. Vs colored AD: 66.5% lower total time. At alpha=0.1, n=127, frozen hit 150-iteration cap without convergence (RMS residual 5.23e-4); do not compute equal-accuracy speedup against that failure.

### Diffusion n=127, alpha=10

| Backend | Outer steps | Krylov steps | Median ms | Verdict |
|---|---:|---:|---:|---|
|analytic sparse|7|N/A|2.755|pass|
|frozen|7|N/A|5.207|failed, RMS residual 26.52|
|FD colored|7|N/A|3.963|pass|
|AD colored|7|N/A|22.528|pass|
|analytic JVP|7|58|8.331|pass|
|initial FD-JVP|5|193|41.776|failed GMRES|
|normalized FD-JVP, h=1e-5|7|58|15.418|pass|
|AD-JVP|7|58|81.053|pass|

The initial FD-JVP baseline failed 30/30 runs. A **post-hoc** direction-normalized perturbation eps=h*(1+norm(u,inf))/norm(v,inf), with zero-vector special case, then passed 120/120 solves across four step sizes and six physical configurations. The initial failure is not a general failure of FD. AD-JVP is 9.73x slower than explicit analytic JVP here and 5.26x slower than the normalized FD-JVP at h=1e-5. At alpha=1, colored AD reduced outer iterations 13→5 relative to frozen but took 16.908 vs 4.899 ms. Iteration improvement alone is not equivalent to wall-time improvement.

### Memory: n=32767, alpha=10, one cold derivative call

| Method | RSS high-water increment MiB | explicit CSC bytes as MiB |
|---|---:|---:|
|analytic sparse|5.625|1.250|
|FD colored|5.625|1.250|
|AD colored|66.375|1.250|
|AD-JVP|63.875|0|

A cold PyTorch runtime can overwhelm sparse storage savings. Not a steady-state full-solver or GPU memory comparison. Sparse storage in this benchmark scales linearly, not quadratically.

## Research interpretation and acceptance

A consistent tangent improves Newton convergence relative to approximate tangents, regardless of how the derivative is obtained. AD's distinctive value is automatic differentiation of the actually implemented residual or energy, particularly for complex constitutive laws/coupling; do not claim better PDE discretization accuracy or wall time without measurements. Report failures, cost, numerical correctness, and independent physics separately.

No production integration, external experimental validation, GPU, MPI, or independent rerun claimed. This is a first reference wave; the original raw run JSON, logs and plots accompany the conversation research package, not checked into this branch. Running the scripts regenerates evidence on the target machine; timing will vary. The numerical gate does not imply performance passed.

Next wave: integrate matched local AD/analytic/FD tangent comparison into existing TensorFEM nonlinear beam/shell benchmarks; extend FVM/DG implicit residuals and preconditioner comparison; measure warmed steady-state RSS, larger 2D/3D grids, compile/setup cost and engineering development effort. Preserve production default paths and validation criteria. Update research report together with tested source and evidence after each increment.
