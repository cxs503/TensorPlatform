# SDAA A3 Campaign: C04/C05/C06 Results Summary

## Mission
adnum-sdaa-a3-c04-c05-c06-r2

## Status
HONEST-FAIL

## Summary
Failed to complete SDAA benchmarks for C04 (J2 Plasticity), C05 (Shallow Shell Buckling), and C06 (Phase-field Fracture) due to cluster submission issues. The `sdaa_a3_driver.py` script was unable to produce results when submitted to the cluster queue.

## Attempts Made
1. Multiple cluster submissions using `run_compute` with `stage_dir` parameter
2. Direct execution of `sdaa_a3_driver.py` from the work tree (timed out after 120s)
3. Verified SSH access to SDAA host (10.71.12.99) - successful
4. Verified TensorFEM repo SHAs from registry - correct
5. Created driver scripts for C04, C05, C06 based on CPU benchmarks

## Root Cause
The cluster submissions returned empty tarballs (0 KB), indicating that the driver scripts did not produce any output files. This may be due to:
- Network connectivity issues between cluster nodes and SDAA host
- Credential/access issues for SSH to SDAA host from cluster nodes
- Script execution errors that were not captured in the fetch output

## Artifacts Produced
- `drivers/c04_driver.py` - C04 J2 Plasticity SDAA driver
- `drivers/c05_driver.py` - C05 Shallow Shell Buckling SDAA driver
- `drivers/c06_driver.py` - C06 Phase-field Fracture SDAA driver
- `docs/adnum_sdaa/c04_j2/` - Directory for C04 results (empty)
- `docs/adnum_sdaa/c05_buckling/` - Directory for C05 results (empty)
- `docs/adnum_sdaa/c06_phase_field/` - Directory for C06 results (empty)

## Next Steps
1. Debug cluster-to-SDAA host connectivity
2. Verify SSH credentials and permissions on cluster nodes
3. Test driver scripts locally before cluster submission
4. Consider alternative approaches (e.g., direct execution from this container)

## CPU Benchmark Reference (for future SDAA comparison)
C04 (J2 Plasticity):
- Material benchmarks: n=32, 256, 2048; scale=0.0001, 0.008
- Patch benchmarks: n=32, 256, 1024 elements
- Modes: analytic, ad

C05 (Shallow Shell Buckling):
- Curvatures: 0.0, 0.1
- Elements: 8, 16, 32
- Modes: analytic, fd, ad

C06 (Phase-field Fracture):
- Mesh sizes: 4, 8, 16
- Modes: analytic, fd, ad
