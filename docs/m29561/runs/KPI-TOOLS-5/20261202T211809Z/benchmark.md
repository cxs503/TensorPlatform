# Benchmark · KPI-TOOLS-5 — ref vs got

* suite: `external-tools/KPI-TOOLS-5`
* ledger generated_at: 2026-12-02T21:18:16+00:00
* ledger digests: `796a47bd3a898b3b36162015553f811a07163209e42151e63a78f7cb06639acc` / `4ea53a416911d94cb46501d133ccbc99c4c2fc4259817952a3824747026a932a`
* cases: 27 (value=21, rel-scored=11, abs-only=10, unscored=6)
* passed 27 / failed 0; within 3% = 11, within 15% = 11; max rel_err = 2.827160e-16

| case_id | ref | got | abs_err | rel_err | tol | 判据 | ref_source |
|---|---|---|---|---|---|---|---|
| `symbolic_cas.antiderivative_identity_residual` | 0 | 0 | 0 | — | 0 | ✓ | fundamental theorem: integrate(diff(f)) - f simplifies to 0 |
| `symbolic_cas.fd_vs_symbolic_abs_err` | 0 | 1.119679e-09 | 1.119679e-09 | — | 1.000000e-04 | ✓ | central finite difference vs sympy's exact derivative at x0=1.7 |
| `numerical_quadrature.quad_vs_pi_abs_err` | 0 | 4.440892e-16 | 4.440892e-16 | — | 1.000000e-10 | ✓ | closed form ∫0^1 4/(1+t²)dt = π |
| `numerical_quadrature.simpson_vs_pi_abs_err` | 0 | 2.664535e-15 | 2.664535e-15 | — | 1.000000e-06 | ✓ | closed form ∫0^1 4/(1+t²)dt = π (independent Simpson rule) |
| `numerical_quadrature.quad_value` | 3.14159 | 3.14159 | 8.881784e-16 | 2.827160e-16 | 1.000000e-10 | ✓ | math.pi (closed form; benchmark ref-vs-got) |
| `blackbox_optimization.best_objective` | 0 | 2.336827e-04 | 2.336827e-04 | — | 0.001 | ✓ | analytic minimum of (x-0.3)²+(y+0.7)² is exactly 0 at (0.3,-0.7) |
| `blackbox_optimization.distance_to_optimum` | 0 | 0.0152867 | 0.0152867 | — | 0.05 | ✓ | analytic minimiser (0.3,-0.7) |
| `automatic_differentiation.grad_vs_analytic_max_abs_err` | 0 | 0 | 0 | — | 1.000000e-10 | ✓ | closed form d/dx Σx³ = 3x² (float64, 257 points) |
| `relational_store.arithmetic_answer` | 42 | 42 | 0 | 0 | 0 | ✓ | integer identity 6*7 = 42 |
| `relational_store.series_sum` | 3.338335e+08 | 3.338335e+08 | 0 | 0 | 0 | ✓ | Σi² for i=1..1000 = n(n+1)(2n+1)/6 = 333833500 (exact integer) |
| `relational_store.server_version_len` | — | 119 | — | — | 20 | ✓ | — |
| `relational_store.public_table_count` | — | 215 | — | — | 1 | ✓ | information_schema.tables: a reachable DB with an empty catalog is not the platform DB |
| `version_control.head_sha_len` | 40 | 40 | 0 | 0 | 0 | ✓ | git object-id width for sha1 repositories |
| `version_control.commit_count` | — | 2412 | — | — | 1 | ✓ | — |
| `version_control.blob_id_reproduced` | 1 | 1 | 0 | 0 | 1 | ✓ | re-derived sha1('blob <n>' + worktree bytes) must equal git rev-parse HEAD:<path> |
| `version_control.blob_catfile_roundtrip` | 1 | 1 | 0 | 0 | 1 | ✓ | git cat-file -p <oid> must return the exact worktree bytes (object store integrity) |
| `native_build_toolchain.h10_abs_err_vs_python` | 0 | 0 | 0 | — | 1.000000e-12 | ✓ | H_10 = Σ1/i (i=1..10) evaluated in CPython float64 |
| `native_build_toolchain.h10_value` | 2.92897 | 2.92897 | 4.440892e-16 | 1.516197e-16 | 1.000000e-15 | ✓ | sum(1/i for i in 1..10) in CPython float64 (cross-language ref-vs-got) |
| `hdf5_store.roundtrip_max_abs_diff` | 0 | 0 | 0 | — | 0 | ✓ | in-memory array is the reference: write→read must be bit-identical |
| `hdf5_store.gzip_attr_preserved` | 1 | 1 | 0 | 0 | 1 | ✓ | declared attribute string must survive a reopen |
| `hdf5_store.gzip_filter_active` | 1 | 1 | 0 | 0 | 1 | ✓ | dataset.compression == 'gzip' after reopen (the filter, not just the bytes) |
| `plotting_engine.png_magic_ok` | — | 1 | — | — | 1 | ✓ | — |
| `plotting_engine.png_bytes` | — | 1176 | — | — | 1000 | ✓ | — |
| `plotting_engine.line_ordinate_abs_err` | 0 | 0.00166667 | 0.00166667 | — | 0.01 | ✓ | axhline(y=0.25) on full-bleed axes: pixel row must decode back to y=0.25 |
| `plotting_engine.ink_pixel_fraction` | — | 0.00333333 | — | — | 0.002 | ✓ | a rendered line covers more than 0.2% of the canvas |
| `json_contract_validation.invalid_inputs_rejected` | 3 | 3 | 0 | 0 | 3 | ✓ | 3 invalid payloads are the reference count that must be rejected |
| `json_contract_validation.valid_roundtrip_ok` | 1 | 1 | 0 | 0 | 1 | ✓ | valid payload round-trips through model_dump_json |

> `rel_err` is blank where the reference is an exact zero (identity residual): dividing by zero would invent a percentage. `unscored` rows have no declared reference and make no accuracy claim.
