# ADNUM matched solver paths and physical checks

Tracking [#1405](https://github.com/cxs503/TensorPlatform/issues/1405). Run these scripts from `benchmarks/adnum_cuda/rtx3090` on both machines. The A100 historical tree and all archived measurements remain unchanged. No platform runtime changes.

## Protocol

Use a fresh process per case with only one visible accelerator. Install the same PyTorch build with Inductor, Python, NumPy and SciPy on both CUDA machines. Keep GPU driver, host compiler, GPU clocks and workload records separately. Pull the original manifests with `python3 scripts/pull_sources.py` and check each selected source has a PASS .adnum_verified file. Any failed or absent checkout blocks a full-source claim. Targeted CPU runs can also use exact module snapshots with .adnum_source_sha markers, with that limitation disclosed.

```sh
set -eu
export ADNUM_SRC="$PWD/src"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 TORCHINDUCTOR_COMPILE_THREADS=1
device=cuda
run=$(mktemp -d)
python3 scripts/dispatch_check.py --device "$device" --out "$run/dispatch.json"
for c in 08 13 09 11
do
  TORCHINDUCTOR_CACHE_DIR="$run/cache-$c" python3 scripts/run_c$c.py --devices "$device" --threads 1 --dtypes fp64 --reps 5 --paired-out "$run/C$c.jsonl"
done
python3 scripts/validate_matched.py "$run" --device "$device"
```

Use `device=cpu` for the CPU protocol. For a separate higher-repeat check run only C13 with --reps 31 in a fresh output directory and keep it separate. Verify both complete CUDA directories using `python3 scripts/validate_matched.py "$rtx" --device cuda --second-card "$a100"`. The validator compares builds, thread counts, device names and repetitions. It does not check drivers. A fresh Inductor cache reduces cache reuse. First call includes construction and invocation and can include shared initialization and warm caches. It is not isolated cold compilation time. Peak CUDA allocation is the maximum incremental PyTorch allocation across all calls including warmup. No CPU memory or device-resident end-to-end claim.

A1-opt (analytic) and A4 (AD) run eager. A1-opt-c and A5 use static fullgraph Inductor with counted compiler callbacks on identical kernel boundaries. Outer algorithms stay eager. C08 compares matrix-free Burgers JVPs inside Newton-GMRES, C09 compares MAC acceleration JVPs before projection with a separate Picard baseline, C11 compares ADER steps and C13 compares collision/stream/BFL steps including tangents. Checks use final states for C08/C09/C11, both state and directional sensitivity for C13. This does not certify every intermediate derivative. Use the analytic median divided by the AD median within each mode. Record every call including the first, one warmup, then randomized blocks. Recompilation during measured blocks, missing compilers or inaccurate reference comparisons invalidate the run. Never pool devices or attach new times to the old CUDA study.

## Diagnostics and physical checks

```sh
python3 scripts/fem_device_check.py C03 --device cuda --out "$run/C03.json"
python3 scripts/dispatch_check.py --device sdaa --out "$run/sdaa.json"
for c in 04 05 06
do
  python3 scripts/fem_device_check.py C$c --device sdaa --out "$run/C$c.json"
done
for c in 13 15
do
  python3 scripts/physics_checks.py C$c "$run/C$c-physics.json"
done
```

Use separate machines as appropriate. Each probe accepts CPU independently. A missing runtime fails explicitly. C03 covers the two failed assembly sizes with legacy and batched AD. C04 enforces the imported constitutive API and source hashes. C05 exercises a device algebra adapter against the native postbuckling endpoint. C06 covers the local element response and tangent. Host sparse assembly and transfer costs are outside C06. These are diagnostic workloads, not a full accelerator rerun.

C13 rejects an old mask and crossing FD stencil, rebuilds the moved geometry from the same initial populations, checks a quiescent control and records both fluid and all-node mass for 12 steps. DRIFT remains a negative observation even when the ledger closes. No derivative through a switching surface. C15 separately runs the real four-particle IceDEM lattice. Symmetric initial separation and balanced inward load cause multiple irreversible tensile ruptures and subsequent contact. The tool stays away. Forward duals pass through native no_grad steps. Compare terminal position sensitivity only if the perturbed discrete fracture and contact histories agree. Report the energy defect across time steps. No inference of continuous event derivatives, large-scale ice physics or validation against experiments.

## Archive CI

`python3 scripts/audit_archive.py` checks the 40 exact git blobs and lists failures, with --require-complete exiting nonzero on any missing largest-size primary pair. The integrity workflow reports known gaps separately. It cannot qualify a device. Use `ADNUM_RESULTS="$run" python3 -m unittest discover -s scripts -p test_matched_paths.py -v` for the full CPU tests including tamper rejection, with CPU receipts and PyTorch present. Historical negatives must remain visible.
