# Negative Results & Toolchain Boundaries (NVIDIA GeForce RTX 3090 CUDA vs 24-Core CPU)

- Total non-OK rows: **1391**
- Distinct `compile_failures`: **425**
- Breakdown by status: `ERROR`=18, `FAIL_ACC`=182, `NO_CONVERGE`=167, `OOM`=4, `TIMEOUT`=41, `UNSUPPORTED`=979

## 1. Compile Failures (`torch.compile` / Inductor / Dynamo)

| Case | Failure Detail |
|---|---|
| C01 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda: compile(element_energy_response[forward]): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=384(dof=780)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=768(dof=1548)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=384(dof=780)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=768(dof=1548)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=16384/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=256/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=262144/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=32/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=4096/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=65536/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=1024/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=16384/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=256/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=262144/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=32/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=4096/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=65536/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [solver/fp32/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=288(dof=588)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=576(dof=1164)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=288(dof=588)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=576(dof=1164)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda: compile(vmap(jacfwd)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda: compile(jacfwd(force)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C06 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C09 | `cuda: compile(res_action_ad_full): InductorError: AttributeError: 'StrictLessThan' object has no attribute 'diff'` |
| C10 | `cuda [local_op_hllc/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_hllc/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda: compile(vmap(jacrev(feq))): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C13 | `cuda [local_jvp/fp64/B=1024/A1-opt-c] torch.compile(static): InductorError: TimeoutError: wall limit 600s exceeded` |
| C14 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda: compile(vmap(jacfwd)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=64/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=64/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C16 | `cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] cuda_graph: RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C16 | `cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] torch.compile(dynamic): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C16 | `cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] torch.compile(static): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C16 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] cuda_graph: RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C16 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(dynamic): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C16 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(static): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C17 | `cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] cuda_graph: RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C17 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] cuda_graph: RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C17 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(static): RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug to PyTorch. ` |
| C18 | `cuda [local_jvp/fp32/s0_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=1024/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=1024/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=16/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=16/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=16/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=256/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=256/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=4/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=4/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=4/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=64/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=64/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp32/s0_B=64/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=1024/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=1024/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=16/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=16/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=16/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=256/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=256/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=4/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=4/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=4/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=64/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=64/A5-Jrev] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp/fp64/s0_B=64/A5] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=1024/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=16/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=16/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=256/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=4/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=4/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=64/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp32/s0_B=64/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=1024/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=16/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=16/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=256/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=4/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=4/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=64/A0g-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C18 | `cuda [local_jvp_scalar/fp64/s0_B=64/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda: compile(vmap(jacfwd)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |

## 2. All Non-OK Benchmark Rows (`OOM` / `FAIL_ACC` / `NO_CONVERGE` / `TIMEOUT` / `UNSUPPORTED` / `ERROR`)

| Case | Kind | Device | Dtype | Size | Method | Cls | Status | Rel Err | Note |
|---|---|---|---|---|---|---|---|---:|---|
| C01 | assembly | cpu | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=31 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=31 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=31 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=63 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=63 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=63 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=127 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=127 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=127 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=511 | A0 | primal | **FAIL_ACC** | 2.60e-03 | rel_err=2.601e-03 > tol=1.0e-03 |
| C01 | assembly | cpu | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=511 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=511 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=511 | A0 | primal | **FAIL_ACC** | 2.60e-03 | rel_err=2.601e-03 > tol=1.0e-03 |
| C01 | assembly | cuda | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=511 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp64 | n=2047 | A2 | fd | **FAIL_ACC** | 1.14e-05 | rel_err=1.139e-05 > tol=1.0e-06; 3-color central FD (matches repo fd_color) |
| C01 | assembly | cpu | fp32 | n=2047 | A0 | primal | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-03 |
| C01 | assembly | cpu | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=2047 | A1-opt | analytic | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-02 |
| C01 | assembly | cpu | fp32 | n=2047 | A2 | fd | **FAIL_ACC** | 1.14e-01 | rel_err=1.139e-01 > tol=1.0e-01; 3-color central FD (matches repo fd_color) |
| C01 | assembly | cpu | fp32 | n=2047 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cpu | fp32 | n=2047 | A4-rev | ad | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-02; element-local vmap(grad_and_value(grad(W))) + vectorized tridiag |
| C01 | assembly | cpu | fp32 | n=2047 | A4-fwd | ad | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-02; element-local vmap(jacfwd(grad(W))) + vectorized tridiag |
| C01 | assembly | cuda | fp64 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=2047 | A2 | fd | **FAIL_ACC** | 1.14e-05 | rel_err=1.139e-05 > tol=1.0e-06; 3-color central FD (matches repo fd_color) |
| C01 | assembly | cuda | fp64 | n=2047 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=2047 | A0 | primal | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-03 |
| C01 | assembly | cuda | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=2047 | A1-opt | analytic | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-02 |
| C01 | assembly | cuda | fp32 | n=2047 | A1-opt-c | analytic | **FAIL_ACC** | 5.74e-02 | rel_err=5.744e-02 > tol=1.0e-02; torch.compile(A1-opt assembly, dynamic=True) |
| C01 | assembly | cuda | fp32 | n=2047 | A2 | fd | **FAIL_ACC** | 1.14e-01 | rel_err=1.139e-01 > tol=1.0e-01; 3-color central FD (matches repo fd_color) |
| C01 | assembly | cuda | fp32 | n=2047 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=2047 | A4-rev | ad | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-02; element-local vmap(grad_and_value(grad(W))) + vectorized tridiag |
| C01 | assembly | cuda | fp32 | n=2047 | A4-fwd | ad | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-02; element-local vmap(jacfwd(grad(W))) + vectorized tridiag |
| C01 | assembly | cuda | fp32 | n=2047 | A5 | ad | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-02; A5=compile(vmap(grad_and_value(grad(W)))) + vectorized tridiag |
| C01 | solver | cpu | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp64 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cpu | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cpu | fp32 | n=63 | A1-opt | analytic | **NO_CONVERGE** | 3.70e-08 | iters=7(ref=7) rms=1.89e-03 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=63 | A1-frozen | analytic | **NO_CONVERGE** | 2.61e-07 | frozen-tangent Picard contrast (non-quadratic convergence); iters=14(ref=7) rms=1.16e-03 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the c |
| C01 | solver | cpu | fp32 | n=63 | A2 | fd | **NO_CONVERGE** | 7.00e-08 | 3-color central FD tangent; iters=6(ref=7) rms=1.81e-03 asym=7.3e-06 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=63 | A3 | ad | **NO_CONVERGE** | 3.70e-08 | 3-color global JVP tangent (repo ad_color); iters=8(ref=7) rms=1.88e-03 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=63 | A4-rev | ad | **NO_CONVERGE** | 3.70e-08 | element-local vmap(grad_and_value(grad(W))); iters=7(ref=7) rms=1.88e-03 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp64 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=63 | A1-opt | analytic | **NO_CONVERGE** | 3.70e-08 | iters=8(ref=7) rms=1.88e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=63 | A1-frozen | analytic | **NO_CONVERGE** | 2.61e-07 | frozen-tangent Picard contrast (non-quadratic convergence); iters=14(ref=7) rms=1.16e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the com |
| C01 | solver | cuda | fp32 | n=63 | A2 | fd | **NO_CONVERGE** | 7.00e-08 | 3-color central FD tangent; iters=6(ref=7) rms=1.87e-03 asym=7.5e-06 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=63 | A3 | ad | **NO_CONVERGE** | 3.70e-08 | 3-color global JVP tangent (repo ad_color); iters=7(ref=7) rms=1.89e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=63 | A4-rev | ad | **NO_CONVERGE** | 3.70e-08 | element-local vmap(grad_and_value(grad(W))); iters=8(ref=7) rms=1.88e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=63 | A5 | ad | **NO_CONVERGE** | 3.70e-08 | A5=compile(vmap(grad_and_value(grad(W)))); iters=7(ref=7) rms=1.88e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cpu | fp32 | n=127 | A1-opt | analytic | **NO_CONVERGE** | 3.26e-08 | iters=8(ref=7) rms=7.33e-03 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=127 | A1-frozen | analytic | **NO_CONVERGE** | 6.83e-07 | frozen-tangent Picard contrast (non-quadratic convergence); iters=15(ref=7) rms=6.05e-03 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the c |
| C01 | solver | cpu | fp32 | n=127 | A2 | fd | **NO_CONVERGE** | 3.26e-08 | 3-color central FD tangent; iters=8(ref=7) rms=7.35e-03 asym=7.3e-06 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=127 | A3 | ad | **NO_CONVERGE** | 3.26e-08 | 3-color global JVP tangent (repo ad_color); iters=8(ref=7) rms=7.33e-03 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=127 | A4-rev | ad | **NO_CONVERGE** | 3.26e-08 | element-local vmap(grad_and_value(grad(W))); iters=8(ref=7) rms=7.33e-03 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp64 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=127 | A1-opt | analytic | **NO_CONVERGE** | 3.26e-08 | iters=8(ref=7) rms=7.33e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=127 | A1-frozen | analytic | **NO_CONVERGE** | 1.68e-06 | frozen-tangent Picard contrast (non-quadratic convergence); iters=13(ref=7) rms=7.47e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the com |
| C01 | solver | cuda | fp32 | n=127 | A2 | fd | **NO_CONVERGE** | 2.31e-07 | 3-color central FD tangent; iters=6(ref=7) rms=7.18e-03 asym=7.5e-06 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=127 | A3 | ad | **NO_CONVERGE** | 3.26e-08 | 3-color global JVP tangent (repo ad_color); iters=8(ref=7) rms=7.33e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=127 | A4-rev | ad | **NO_CONVERGE** | 4.28e-08 | element-local vmap(grad_and_value(grad(W))); iters=6(ref=7) rms=7.11e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=127 | A5 | ad | **NO_CONVERGE** | 3.26e-08 | A5=compile(vmap(grad_and_value(grad(W)))); iters=8(ref=7) rms=7.33e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cpu | fp32 | n=511 | A1-opt | analytic | **NO_CONVERGE** | 3.49e-05 | iters=5(ref=7) rms=1.36e-01 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=511 | A1-frozen | analytic | **NO_CONVERGE** | 8.09e-07 | frozen-tangent Picard contrast (non-quadratic convergence); iters=16(ref=7) rms=9.94e-02 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the c |
| C01 | solver | cpu | fp32 | n=511 | A2 | fd | **NO_CONVERGE** | 5.58e-06 | 3-color central FD tangent; iters=7(ref=7) rms=1.01e-01 asym=7.2e-06 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=511 | A3 | ad | **NO_CONVERGE** | 8.62e-06 | 3-color global JVP tangent (repo ad_color); iters=8(ref=7) rms=1.20e-01 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=511 | A4-rev | ad | **NO_CONVERGE** | 8.49e-06 | element-local vmap(grad_and_value(grad(W))); iters=10(ref=7) rms=1.18e-01 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp64 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=511 | A1-opt | analytic | **NO_CONVERGE** | 3.50e-05 | iters=5(ref=7) rms=1.18e-01 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=511 | A1-frozen | analytic | **NO_CONVERGE** | 4.60e-07 | frozen-tangent Picard contrast (non-quadratic convergence); iters=18(ref=7) rms=1.09e-01 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the com |
| C01 | solver | cuda | fp32 | n=511 | A2 | fd | **NO_CONVERGE** | 1.92e-06 | 3-color central FD tangent; iters=11(ref=7) rms=1.00e-01 asym=7.2e-06 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=511 | A3 | ad | **NO_CONVERGE** | 8.41e-06 | 3-color global JVP tangent (repo ad_color); iters=11(ref=7) rms=1.17e-01 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=511 | A4-rev | ad | **NO_CONVERGE** | 1.45e-07 | element-local vmap(grad_and_value(grad(W))); iters=21(ref=7) rms=9.91e-02 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=511 | A5 | ad | **NO_CONVERGE** | 3.47e-05 | A5=compile(vmap(grad_and_value(grad(W)))); iters=7(ref=7) rms=1.22e-01 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cpu | fp32 | n=2047 | A1-opt | analytic | **NO_CONVERGE** | 4.31e-08 | iters=7(ref=7) rms=1.88e+00 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=2047 | A1-frozen | analytic | **NO_CONVERGE** | 2.11e-04 | frozen-tangent Picard contrast (non-quadratic convergence); iters=7(ref=7) rms=2.18e+00 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the co |
| C01 | solver | cpu | fp32 | n=2047 | A2 | fd | **NO_CONVERGE** | 3.41e-03 | 3-color central FD tangent; iters=8(ref=7) rms=2.08e+00 asym=1.5e-05 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=2047 | A3 | ad | **NO_CONVERGE** | 4.31e-08 | 3-color global JVP tangent (repo ad_color); iters=7(ref=7) rms=1.88e+00 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cpu | fp32 | n=2047 | A4-rev | ad | **NO_CONVERGE** | 4.31e-08 | element-local vmap(grad_and_value(grad(W))); iters=7(ref=7) rms=1.88e+00 asym=0.0e+00 lin=spsolve tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp64 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=2047 | A1-opt | analytic | **NO_CONVERGE** | 5.23e-01 | iters=12(ref=7) rms=5.38e+01 asym=0.0e+00 lin=pcr tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=2047 | A1-frozen | analytic | **NO_CONVERGE** | 5.25e-01 | frozen-tangent Picard contrast (non-quadratic convergence); iters=7(ref=7) rms=5.38e+01 asym=0.0e+00 lin=pcr tol=1e-03; solver did not converge under the common |
| C01 | solver | cuda | fp32 | n=2047 | A2 | fd | **NO_CONVERGE** | 2.34e-01 | 3-color central FD tangent; iters=62(ref=7) rms=5.76e+01 asym=1.1e-05 lin=pcr tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=2047 | A3 | ad | **NO_CONVERGE** | 5.25e-01 | 3-color global JVP tangent (repo ad_color); iters=4(ref=7) rms=5.38e+01 asym=0.0e+00 lin=pcr tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=2047 | A4-rev | ad | **NO_CONVERGE** | 5.25e-01 | element-local vmap(grad_and_value(grad(W))); iters=2(ref=7) rms=5.39e+01 asym=0.0e+00 lin=pcr tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=2047 | A5 | ad | **NO_CONVERGE** | 5.25e-01 | A5=compile(vmap(grad_and_value(grad(W)))); iters=2(ref=7) rms=5.39e+01 asym=0.0e+00 lin=pcr tol=1e-03; solver did not converge under the common criterion |
| C02 | local_op | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cpu | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cpu | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | assembly | cpu | fp32 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cpu | fp32 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | assembly | cpu | fp32 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cpu | fp32 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=8(dof=24) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=8(dof=24) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=8(dof=24) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=8(dof=24) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | assembly | cuda | fp64 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A1-opt-c | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A5 | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | assembly | cpu | fp32 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cpu | fp32 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=16(dof=48) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=16(dof=48) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=16(dof=48) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=16(dof=48) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | assembly | cuda | fp64 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A1-opt-c | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A5 | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | assembly | cpu | fp32 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cpu | fp32 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=32(dof=96) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=32(dof=96) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=32(dof=96) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=32(dof=96) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | assembly | cuda | fp64 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A1-opt-c | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A5 | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | assembly | cpu | fp32 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cpu | fp32 | ne=64(dof=192) | A1-opt | analytic | **FAIL_ACC** | 9.16e-02 | rel_err=9.156e-02 > tol=1.0e-02 |
| C02 | assembly | cpu | fp32 | ne=64(dof=192) | A2 | fd | **FAIL_ACC** | 4.97e-01 | rel_err=4.972e-01 > tol=1.0e-01 |
| C02 | assembly | cpu | fp32 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cpu | fp32 | ne=64(dof=192) | A4-rev | ad | **FAIL_ACC** | 9.16e-02 | rel_err=9.156e-02 > tol=1.0e-02 |
| C02 | assembly | cpu | fp32 | ne=64(dof=192) | A4-fwd | ad | **FAIL_ACC** | 9.16e-02 | rel_err=9.156e-02 > tol=1.0e-02 |
| C02 | solver | cpu | fp32 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=64(dof=192) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=64(dof=192) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cpu | fp32 | ne=64(dof=192) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cpu | fp32 | ne=64(dof=192) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | assembly | cuda | fp64 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A1-opt | analytic | **FAIL_ACC** | 9.02e-02 | rel_err=9.025e-02 > tol=1.0e-02 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A1-opt-c | analytic | **FAIL_ACC** | 9.16e-02 | rel_err=9.156e-02 > tol=1.0e-02 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A2 | fd | **FAIL_ACC** | 4.97e-01 | rel_err=4.972e-01 > tol=1.0e-01 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A4-rev | ad | **FAIL_ACC** | 9.02e-02 | rel_err=9.025e-02 > tol=1.0e-02 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A4-fwd | ad | **FAIL_ACC** | 9.02e-02 | rel_err=9.025e-02 > tol=1.0e-02 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A5 | ad | **FAIL_ACC** | 9.16e-02 | rel_err=9.156e-02 > tol=1.0e-02; A5=compile(element_energy_response[reverse]) |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A1-opt-c | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A5 | ad | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C03 | local_op | cpu | fp64 | B=32 | A4-fwd | ad | **FAIL_ACC** | 3.94e+04 | rel_err=3.939e+04 > tol=1.0e-09 |
| C03 | local_op | cpu | fp32 | B=32 | A4-fwd | ad | **FAIL_ACC** | 3.94e+04 | rel_err=3.939e+04 > tol=1.0e-02 |
| C03 | local_op | cpu | fp64 | B=256 | A4-fwd | ad | **FAIL_ACC** | 2.33e+05 | rel_err=2.332e+05 > tol=1.0e-09 |
| C03 | local_op | cpu | fp32 | B=256 | A4-fwd | ad | **FAIL_ACC** | 2.33e+05 | rel_err=2.332e+05 > tol=1.0e-02 |
| C03 | local_op | cpu | fp64 | B=1024 | A4-fwd | ad | **FAIL_ACC** | 1.32e+06 | rel_err=1.325e+06 > tol=1.0e-09 |
| C03 | local_op | cpu | fp32 | B=1024 | A4-fwd | ad | **FAIL_ACC** | 1.32e+06 | rel_err=1.325e+06 > tol=1.0e-02 |
| C03 | local_op | cpu | fp64 | B=4096 | A4-fwd | ad | **FAIL_ACC** | 2.80e+07 | rel_err=2.803e+07 > tol=1.0e-09 |
| C03 | local_op | cpu | fp32 | B=4096 | A4-fwd | ad | **FAIL_ACC** | 2.80e+07 | rel_err=2.803e+07 > tol=1.0e-02 |
| C03 | local_op | cpu | fp64 | B=16384 | A4-fwd | ad | **FAIL_ACC** | 3.09e+07 | rel_err=3.092e+07 > tol=1.0e-09 |
| C03 | local_op | cpu | fp32 | B=16384 | A4-fwd | ad | **FAIL_ACC** | 3.09e+07 | rel_err=3.092e+07 > tol=1.0e-02 |
| C03 | local_op | cpu | fp64 | B=65536 | A4-fwd | ad | **FAIL_ACC** | 1.10e+09 | rel_err=1.104e+09 > tol=1.0e-09 |
| C03 | local_op | cpu | fp32 | B=65536 | A4-fwd | ad | **FAIL_ACC** | 1.10e+09 | rel_err=1.104e+09 > tol=1.0e-02 |
| C03 | local_op | cpu | fp64 | B=262144 | A4-fwd | ad | **FAIL_ACC** | 1.03e+09 | rel_err=1.027e+09 > tol=1.0e-09 |
| C03 | local_op | cpu | fp32 | B=262144 | A4-fwd | ad | **FAIL_ACC** | 1.03e+09 | rel_err=1.027e+09 > tol=1.0e-02 |
| C03 | solver | cpu | fp32 | E=576(dof=1164) | A1-orig | analytic | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cpu | fp32 | E=576(dof=1164) | A1-opt | analytic | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cpu | fp32 | E=576(dof=1164) | A4-rev | ad | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A1-orig | analytic | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A1-opt | analytic | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A4-rev | ad | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A1-opt-c | analytic | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A5 | ad | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C04 | local_op | cpu | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.18e-01 | rel_err=1.184e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.18e-01 | rel_err=1.184e-01 > tol=1.0e-01 |
| C04 | local_op | cpu | fp64 | B=1024 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cpu | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.167e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp64 | B=1024 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.167e-01 > tol=1.0e-01 |
| C04 | local_op | cpu | fp64 | B=4096 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cpu | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.168e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp64 | B=4096 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.168e-01 > tol=1.0e-01 |
| C04 | local_op | cpu | fp64 | B=16384 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cpu | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.168e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp64 | B=16384 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.168e-01 > tol=1.0e-01 |
| C04 | local_op | cpu | fp64 | B=65536 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cpu | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.169e-01 > tol=1.0e-01; reps reduced 5->2 (single=5.025s) |
| C04 | local_op | cuda | fp64 | B=65536 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.169e-01 > tol=1.0e-01 |
| C04 | local_op | cpu | fp64 | B=262144 | A2 | fd | **FAIL_ACC** | 2.92e-06 | rel_err=2.918e-06 > tol=1.0e-06 |
| C04 | local_op | cpu | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.169e-01 > tol=1.0e-01; reps reduced 5->2 (single=5.424s) |
| C04 | local_op | cuda | fp64 | B=262144 | A2 | fd | **FAIL_ACC** | 2.92e-06 | rel_err=2.918e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.169e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cpu | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.163e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.163e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cpu | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.163e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.163e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cpu | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cpu | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cpu | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cpu | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01; reps reduced 5->3 (single=4.283s) |
| C04 | local_op_elastic | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cpu | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01; reps reduced 5->2 (single=5.011s) |
| C04 | local_op_elastic | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | assembly | cpu | fp32 | n=1(E=1,dof=8) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | assembly | cuda | fp32 | n=1(E=1,dof=8) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | solver | cuda | fp32 | n=1(E=1,dof=8) | A2 | fd | **TIMEOUT** | 2.66e-05 | single probe 16.27s > max_single=15s |
| C04 | solver | cuda | fp32 | n=1(E=1,dof=8) | A3-orig | ad | **TIMEOUT** | 1.20e-05 | thin-adapter: explicit device fext=zeros passed to repo solve_step |
| C04 | assembly | cpu | fp32 | n=2(E=4,dof=18) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | solver | cpu | fp32 | n=2(E=4,dof=18) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | assembly | cuda | fp32 | n=2(E=4,dof=18) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | solver | cuda | fp32 | n=2(E=4,dof=18) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | solver | cuda | fp32 | n=2(E=4,dof=18) | A3-orig | ad | **TIMEOUT** | 2.35e-04 | thin-adapter: explicit device fext=zeros passed to repo solve_step |
| C04 | assembly | cpu | fp32 | n=4(E=16,dof=50) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | solver | cpu | fp32 | n=4(E=16,dof=50) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | solver | cpu | fp32 | n=4(E=16,dof=50) | A3-orig | ad | **TIMEOUT** | 9.77e-07 | single probe 15.25s > max_single=15s |
| C04 | assembly | cuda | fp32 | n=4(E=16,dof=50) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | solver | cuda | fp32 | n=4(E=16,dof=50) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | solver | cuda | fp32 | n=4(E=16,dof=50) | A3-orig | ad | **TIMEOUT** | 1.15e-06 | thin-adapter: explicit device fext=zeros passed to repo solve_step |
| C04 | solver | cpu | fp64 | n=8(E=64,dof=162) | A1-orig | analytic | **TIMEOUT** | 0.00e+00 | single probe 20.32s > max_single=15s |
| C04 | solver | cpu | fp64 | n=8(E=64,dof=162) | A2 | fd | **TIMEOUT** | 8.89e-13 | single probe 52.04s > max_single=15s |
| C04 | solver | cpu | fp64 | n=8(E=64,dof=162) | A3-orig | ad | **TIMEOUT** | 1.04e-12 | single probe 22.46s > max_single=15s |
| C04 | solver | cpu | fp64 | n=8(E=64,dof=162) | A4-fwd | ad | **TIMEOUT** | 1.16e-12 | single probe 21.02s > max_single=15s |
| C04 | assembly | cpu | fp32 | n=8(E=64,dof=162) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | solver | cpu | fp32 | n=8(E=64,dof=162) | A1-orig | analytic | **TIMEOUT** | 1.20e-06 | single probe 87.46s > max_single=15s |
| C04 | solver | cpu | fp32 | n=8(E=64,dof=162) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | solver | cpu | fp32 | n=8(E=64,dof=162) | A3-orig | ad | **TIMEOUT** | 2.54e-06 | single probe 131.35s > max_single=15s |
| C04 | assembly | cuda | fp32 | n=8(E=64,dof=162) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | solver | cuda | fp32 | n=8(E=64,dof=162) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | solver | cuda | fp32 | n=8(E=64,dof=162) | A3-orig | ad | **TIMEOUT** | 1.32e-06 | thin-adapter: explicit device fext=zeros passed to repo solve_step |
| C05 | local_op | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 1.43e-01 | rel_err=1.430e-01 > tol=1.0e-01 |
| C05 | local_op | cpu | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=32 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Double but found Float |
| C05 | local_op | cuda | fp64 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 1.43e-01 | rel_err=1.430e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=32 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Float but found Double |
| C05 | local_op | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.33e-01 | rel_err=1.331e-01 > tol=1.0e-01 |
| C05 | local_op | cpu | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=256 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Double but found Float |
| C05 | local_op | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.33e-01 | rel_err=1.331e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=256 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Float but found Double |
| C05 | local_op | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 1.33e-01 | rel_err=1.331e-01 > tol=1.0e-01 |
| C05 | local_op | cpu | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=1024 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Double but found Float |
| C05 | local_op | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 1.33e-01 | rel_err=1.331e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=1024 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Float but found Double |
| C05 | local_op | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 1.27e-01 | rel_err=1.272e-01 > tol=1.0e-01 |
| C05 | local_op | cpu | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=4096 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Double but found Float |
| C05 | local_op | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 1.27e-01 | rel_err=1.272e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=4096 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Float but found Double |
| C05 | local_op | cpu | fp64 | B=16384 | A3-orig | ad | **TIMEOUT** | 2.67e-16 | single probe 36.86s > max_single=15s |
| C05 | local_op | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.25e-01 | rel_err=1.251e-01 > tol=1.0e-01 |
| C05 | local_op | cpu | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=16384 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Double but found Float |
| C05 | local_op | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.25e-01 | rel_err=1.251e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=16384 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Float but found Double |
| C05 | local_op | cpu | fp64 | B=65536 | A3-orig | ad | **TIMEOUT** | 2.63e-16 | single probe 149.88s > max_single=15s |
| C05 | local_op | cpu | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 1.23e-01 | rel_err=1.231e-01 > tol=1.0e-01; reps reduced 5->4 (single=3.486s) |
| C05 | local_op | cpu | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=65536 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Double but found Float |
| C05 | local_op | cuda | fp64 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 1.23e-01 | rel_err=1.231e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=65536 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Float but found Double |
| C05 | local_op | cpu | fp64 | B=262144 | A1-orig | analytic | **TIMEOUT** | 2.46e-16 | single probe 54.95s > max_single=15s |
| C05 | local_op | cpu | fp64 | B=262144 | A3-orig | ad | **TIMEOUT** | NA | wall limit 240s exceeded |
| C05 | local_op | cpu | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 1.15e-01 | rel_err=1.153e-01 > tol=1.0e-01; reps reduced 5->4 (single=3.666s) |
| C05 | local_op | cpu | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cpu | fp32 | B=262144 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Double but found Float |
| C05 | local_op | cuda | fp64 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 1.15e-01 | rel_err=1.153e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=262144 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: expected scalar type Float but found Double |
| C05 | assembly | cpu | fp32 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cpu | fp32 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cpu | fp32 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cpu | fp32 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cpu | fp32 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cpu | fp32 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=32(nf=64) | A1-opt | analytic | **FAIL_ACC** | 2.18e-02 | rel_err=2.184e-02 > tol=1.0e-02 |
| C05 | solver | cpu | fp32 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=32(nf=64) | A4-rev | ad | **FAIL_ACC** | 2.17e-02 | rel_err=2.170e-02 > tol=1.0e-02 |
| C05 | solver | cpu | fp32 | ne=32(nf=64) | A4-fwd | ad | **FAIL_ACC** | 2.18e-02 | rel_err=2.178e-02 > tol=1.0e-02 |
| C05 | assembly | cuda | fp64 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A1-opt | analytic | **FAIL_ACC** | 2.21e-02 | rel_err=2.214e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A1-opt-c | analytic | **FAIL_ACC** | 2.21e-02 | rel_err=2.212e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A4-rev | ad | **FAIL_ACC** | 2.19e-02 | rel_err=2.187e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A4-fwd | ad | **FAIL_ACC** | 2.17e-02 | rel_err=2.169e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A5 | ad | **FAIL_ACC** | 2.20e-02 | rel_err=2.200e-02 > tol=1.0e-02; A5=compile(jacrev(force)) |
| C05 | assembly | cpu | fp32 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cpu | fp32 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=64(nf=128) | A1-opt | analytic | **FAIL_ACC** | 1.62e-02 | rel_err=1.616e-02 > tol=1.0e-02 |
| C05 | solver | cpu | fp32 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=64(nf=128) | A4-rev | ad | **FAIL_ACC** | 1.59e-02 | rel_err=1.594e-02 > tol=1.0e-02 |
| C05 | solver | cpu | fp32 | ne=64(nf=128) | A4-fwd | ad | **FAIL_ACC** | 1.94e-02 | rel_err=1.941e-02 > tol=1.0e-02 |
| C05 | assembly | cuda | fp64 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A1-opt | analytic | **FAIL_ACC** | 1.98e-02 | rel_err=1.976e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A1-opt-c | analytic | **FAIL_ACC** | 1.98e-02 | rel_err=1.976e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A4-rev | ad | **FAIL_ACC** | 1.49e-02 | rel_err=1.492e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A4-fwd | ad | **FAIL_ACC** | 1.85e-02 | rel_err=1.846e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A5 | ad | **FAIL_ACC** | 1.49e-02 | rel_err=1.492e-02 > tol=1.0e-02; A5=compile(jacrev(force)) |
| C05 | solver | cpu | fp64 | ne=128(nf=256) | A4-rev | ad | **TIMEOUT** | 7.71e-11 | single probe 17.06s > max_single=15s |
| C05 | solver | cpu | fp64 | ne=128(nf=256) | A4-fwd | ad | **TIMEOUT** | 4.33e-11 | single probe 18.49s > max_single=15s |
| C05 | assembly | cpu | fp32 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cpu | fp32 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=128(nf=256) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: nonpositive tangent at converged equilibrium (lam=-8.348e-04) — did not converge |
| C05 | solver | cpu | fp32 | ne=128(nf=256) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: nonpositive tangent at converged equilibrium (lam=-3.404e-03) — did not converge |
| C05 | solver | cpu | fp32 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cpu | fp32 | ne=128(nf=256) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: nonpositive tangent at converged equilibrium (lam=-8.348e-04) — did not converge |
| C05 | solver | cpu | fp32 | ne=128(nf=256) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: nonpositive tangent at converged equilibrium (lam=-8.348e-04) — did not converge |
| C05 | assembly | cuda | fp64 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: line search failed at factor=1.6 — did not converge |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A1-opt-c | analytic | **NO_CONVERGE** | NA | RuntimeError: line search failed at factor=1.6 — did not converge |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: line search failed at factor=1.6 — did not converge |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A4-rev | ad | **NO_CONVERGE** | NA | RuntimeError: line search failed at factor=1.6 — did not converge |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A4-fwd | ad | **NO_CONVERGE** | NA | RuntimeError: line search failed at factor=1.8 — did not converge |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A5 | ad | **NO_CONVERGE** | NA | RuntimeError: line search failed at factor=1.6 — did not converge |
| C06 | local_op | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cpu | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 1.07e-01 | rel_err=1.071e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 1.07e-01 | rel_err=1.071e-01 > tol=1.0e-01 |
| C06 | local_op | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cpu | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.13e-01 | rel_err=1.131e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.13e-01 | rel_err=1.131e-01 > tol=1.0e-01 |
| C06 | local_op | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cpu | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 1.18e-01 | rel_err=1.181e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 1.18e-01 | rel_err=1.181e-01 > tol=1.0e-01 |
| C06 | local_op | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cpu | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 1.14e-01 | rel_err=1.138e-01 > tol=1.0e-01; reps reduced 5->4 (single=3.056s) |
| C06 | local_op | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 1.14e-01 | rel_err=1.138e-01 > tol=1.0e-01 |
| C06 | local_op | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cpu | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.24e-01 | rel_err=1.238e-01 > tol=1.0e-01; reps reduced 5->4 (single=3.267s) |
| C06 | local_op | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.24e-01 | rel_err=1.238e-01 > tol=1.0e-01 |
| C06 | local_op | cpu | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cpu | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 1.17e-01 | rel_err=1.166e-01 > tol=1.0e-01; reps reduced 5->1 (single=8.863s) |
| C06 | local_op | cuda | fp64 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 1.17e-01 | rel_err=1.166e-01 > tol=1.0e-01 |
| C06 | local_op | cpu | fp64 | B=262144 | A2 | fd | **TIMEOUT** | 3.31e-13 | single probe 15.13s > max_single=15s |
| C06 | local_op | cpu | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cpu | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 1.24e-01 | rel_err=1.240e-01 > tol=1.0e-01; reps reduced 5->1 (single=11.693s) |
| C06 | local_op | cuda | fp64 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 1.24e-01 | rel_err=1.240e-01 > tol=1.0e-01 |
| C06 | assembly | cpu | fp32 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cpu | fp32 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=4(E=16,dof=75) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0016 |
| C06 | solver | cpu | fp32 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=4(E=16,dof=75) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0016 |
| C06 | solver | cuda | fp32 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cpu | fp64 | n=8(E=64,dof=243) | A2 | fd | **FAIL_ACC** | 6.16e-03 | rel_err=6.164e-03 > tol=1.0e-06 |
| C06 | assembly | cpu | fp32 | n=8(E=64,dof=243) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cpu | fp32 | n=8(E=64,dof=243) | A2 | fd | **FAIL_ACC** | 1.12e-01 | rel_err=1.125e-01 > tol=1.0e-01 |
| C06 | assembly | cpu | fp32 | n=8(E=64,dof=243) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=8(E=64,dof=243) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=8(E=64,dof=243) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0016 |
| C06 | solver | cpu | fp32 | n=8(E=64,dof=243) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=8(E=64,dof=243) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=8(E=64,dof=243) | A2 | fd | **FAIL_ACC** | 6.16e-03 | rel_err=6.164e-03 > tol=1.0e-06 |
| C06 | assembly | cuda | fp64 | n=8(E=64,dof=243) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=8(E=64,dof=243) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=8(E=64,dof=243) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=8(E=64,dof=243) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=8(E=64,dof=243) | A2 | fd | **FAIL_ACC** | 1.12e-01 | rel_err=1.125e-01 > tol=1.0e-01 |
| C06 | assembly | cuda | fp32 | n=8(E=64,dof=243) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=8(E=64,dof=243) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=8(E=64,dof=243) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0012 |
| C06 | solver | cuda | fp32 | n=8(E=64,dof=243) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cpu | fp64 | n=16(E=256,dof=867) | A2 | fd | **FAIL_ACC** | 1.69e-02 | rel_err=1.690e-02 > tol=1.0e-06 |
| C06 | assembly | cpu | fp32 | n=16(E=256,dof=867) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cpu | fp32 | n=16(E=256,dof=867) | A2 | fd | **FAIL_ACC** | 1.04e-01 | rel_err=1.041e-01 > tol=1.0e-01 |
| C06 | assembly | cpu | fp32 | n=16(E=256,dof=867) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=16(E=256,dof=867) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=16(E=256,dof=867) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0004 |
| C06 | solver | cpu | fp32 | n=16(E=256,dof=867) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=16(E=256,dof=867) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=16(E=256,dof=867) | A2 | fd | **FAIL_ACC** | 1.69e-02 | rel_err=1.690e-02 > tol=1.0e-06 |
| C06 | assembly | cuda | fp64 | n=16(E=256,dof=867) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=16(E=256,dof=867) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=16(E=256,dof=867) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=16(E=256,dof=867) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=16(E=256,dof=867) | A2 | fd | **FAIL_ACC** | 1.04e-01 | rel_err=1.041e-01 > tol=1.0e-01 |
| C06 | assembly | cuda | fp32 | n=16(E=256,dof=867) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=16(E=256,dof=867) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=16(E=256,dof=867) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0004 |
| C06 | solver | cuda | fp32 | n=16(E=256,dof=867) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cpu | fp64 | n=24(E=576,dof=1875) | A2 | fd | **FAIL_ACC** | 1.90e-02 | rel_err=1.898e-02 > tol=1.0e-06 |
| C06 | assembly | cpu | fp32 | n=24(E=576,dof=1875) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cpu | fp32 | n=24(E=576,dof=1875) | A2 | fd | **FAIL_ACC** | 1.10e-01 | rel_err=1.103e-01 > tol=1.0e-01 |
| C06 | assembly | cpu | fp32 | n=24(E=576,dof=1875) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=24(E=576,dof=1875) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=24(E=576,dof=1875) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0012 |
| C06 | solver | cpu | fp32 | n=24(E=576,dof=1875) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=24(E=576,dof=1875) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=24(E=576,dof=1875) | A2 | fd | **FAIL_ACC** | 1.90e-02 | rel_err=1.898e-02 > tol=1.0e-06 |
| C06 | assembly | cuda | fp64 | n=24(E=576,dof=1875) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=24(E=576,dof=1875) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=24(E=576,dof=1875) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=24(E=576,dof=1875) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=24(E=576,dof=1875) | A2 | fd | **FAIL_ACC** | 1.10e-01 | rel_err=1.103e-01 > tol=1.0e-01 |
| C06 | assembly | cuda | fp32 | n=24(E=576,dof=1875) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=24(E=576,dof=1875) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=24(E=576,dof=1875) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0012 |
| C06 | solver | cuda | fp32 | n=24(E=576,dof=1875) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cpu | fp64 | n=32(E=1024,dof=3267) | A2 | fd | **FAIL_ACC** | 2.58e-02 | rel_err=2.577e-02 > tol=1.0e-06 |
| C06 | assembly | cpu | fp32 | n=32(E=1024,dof=3267) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cpu | fp32 | n=32(E=1024,dof=3267) | A2 | fd | **FAIL_ACC** | 1.23e-01 | rel_err=1.230e-01 > tol=1.0e-01 |
| C06 | assembly | cpu | fp32 | n=32(E=1024,dof=3267) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=32(E=1024,dof=3267) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cpu | fp32 | n=32(E=1024,dof=3267) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0012 |
| C06 | solver | cpu | fp32 | n=32(E=1024,dof=3267) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=32(E=1024,dof=3267) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=32(E=1024,dof=3267) | A2 | fd | **FAIL_ACC** | 2.58e-02 | rel_err=2.577e-02 > tol=1.0e-06 |
| C06 | assembly | cuda | fp64 | n=32(E=1024,dof=3267) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=32(E=1024,dof=3267) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=32(E=1024,dof=3267) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=32(E=1024,dof=3267) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=32(E=1024,dof=3267) | A2 | fd | **FAIL_ACC** | 1.23e-01 | rel_err=1.230e-01 > tol=1.0e-01 |
| C06 | assembly | cuda | fp32 | n=32(E=1024,dof=3267) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=32(E=1024,dof=3267) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=32(E=1024,dof=3267) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0012 |
| C06 | solver | cuda | fp32 | n=32(E=1024,dof=3267) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C07 | assembly | cpu | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cpu | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cpu | fp32 | n=1023 | A0 | primal | **FAIL_ACC** | 5.11e-03 | rel_err=5.107e-03 > tol=1.0e-03 |
| C07 | assembly | cpu | fp32 | n=1023 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=1023 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=1023 | A0 | primal | **FAIL_ACC** | 5.11e-03 | rel_err=5.107e-03 > tol=1.0e-03 |
| C07 | assembly | cuda | fp32 | n=1023 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cpu | fp32 | n=4095 | A0 | primal | **FAIL_ACC** | 9.01e-02 | rel_err=9.013e-02 > tol=1.0e-03 |
| C07 | assembly | cpu | fp32 | n=4095 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=4095 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=4095 | A0 | primal | **FAIL_ACC** | 9.01e-02 | rel_err=9.013e-02 > tol=1.0e-03 |
| C07 | assembly | cuda | fp32 | n=4095 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cpu | fp32 | n=32767 | A0 | primal | **FAIL_ACC** | 6.00e+00 | rel_err=5.998e+00 > tol=1.0e-03 |
| C07 | assembly | cpu | fp32 | n=32767 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=32767 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=32767 | A0 | primal | **FAIL_ACC** | 6.00e+00 | rel_err=5.998e+00 > tol=1.0e-03 |
| C07 | assembly | cuda | fp32 | n=32767 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | solver | cpu | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cpu | fp32 | n=31 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=199 rms=4.23e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common |
| C07 | solver | cuda | fp64 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=31 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=16 rms=4.23e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=4.02e-01); solver did no |
| C07 | solver | cpu | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cpu | fp32 | n=63 | A1-opt | analytic | **NO_CONVERGE** | 3.34e-08 | matrix-free analytic JVP Newton-Krylov; iters=6 krylov=44 rms=1.12e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the common cr |
| C07 | solver | cpu | fp32 | n=63 | A1-direct | analytic | **NO_CONVERGE** | 3.34e-08 | explicit analytic tridiag direct Newton contrast; iters=6 krylov=0 rms=1.34e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the  |
| C07 | solver | cpu | fp32 | n=63 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=203 rms=4.19e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common |
| C07 | solver | cpu | fp32 | n=63 | A3 | ad | **NO_CONVERGE** | 3.34e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=6 krylov=0 rms=1.34e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge  |
| C07 | solver | cpu | fp32 | n=63 | A4 | ad | **NO_CONVERGE** | 3.44e-08 | matrix-free torch.func.jvp Newton-Krylov; iters=6 krylov=45 rms=1.15e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the common  |
| C07 | solver | cuda | fp64 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=63 | A1-opt | analytic | **NO_CONVERGE** | 3.54e-08 | matrix-free analytic JVP Newton-Krylov; iters=7 krylov=40 rms=1.45e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the commo |
| C07 | solver | cuda | fp32 | n=63 | A1-direct | analytic | **NO_CONVERGE** | 3.44e-08 | explicit analytic tridiag direct Newton contrast; iters=6 krylov=0 rms=1.16e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under  |
| C07 | solver | cuda | fp32 | n=63 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=17 rms=4.19e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.61e+00); solver did no |
| C07 | solver | cuda | fp32 | n=63 | A3 | ad | **NO_CONVERGE** | 3.44e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=6 krylov=0 rms=1.16e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cuda | fp32 | n=63 | A5 | ad | **NO_CONVERGE** | 3.60e-08 | A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=6 krylov=36 rms=1.37e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cpu | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cpu | fp32 | n=127 | A1-opt | analytic | **NO_CONVERGE** | 4.20e-08 | matrix-free analytic JVP Newton-Krylov; iters=7 krylov=54 rms=5.75e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the common cr |
| C07 | solver | cpu | fp32 | n=127 | A1-direct | analytic | **NO_CONVERGE** | 4.20e-08 | explicit analytic tridiag direct Newton contrast; iters=9 krylov=0 rms=5.76e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the  |
| C07 | solver | cpu | fp32 | n=127 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=161 rms=5.80e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common |
| C07 | solver | cpu | fp32 | n=127 | A3 | ad | **NO_CONVERGE** | 4.20e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=9 krylov=0 rms=5.76e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge  |
| C07 | solver | cpu | fp32 | n=127 | A4 | ad | **NO_CONVERGE** | 4.20e-08 | matrix-free torch.func.jvp Newton-Krylov; iters=7 krylov=49 rms=5.70e-03 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the common  |
| C07 | solver | cuda | fp64 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=127 | A1-opt | analytic | **NO_CONVERGE** | 4.20e-08 | matrix-free analytic JVP Newton-Krylov; iters=7 krylov=39 rms=5.72e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the commo |
| C07 | solver | cuda | fp32 | n=127 | A1-direct | analytic | **NO_CONVERGE** | 4.20e-08 | explicit analytic tridiag direct Newton contrast; iters=7 krylov=0 rms=5.75e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under  |
| C07 | solver | cuda | fp32 | n=127 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=11 rms=5.80e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.06e-01); solver did no |
| C07 | solver | cuda | fp32 | n=127 | A3 | ad | **NO_CONVERGE** | 4.20e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=7 krylov=0 rms=5.75e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cuda | fp32 | n=127 | A4 | ad | **NO_CONVERGE** | 4.20e-08 | matrix-free torch.func.jvp Newton-Krylov; iters=7 krylov=39 rms=5.75e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the com |
| C07 | solver | cuda | fp32 | n=127 | A5 | ad | **NO_CONVERGE** | 4.20e-08 | A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=8 krylov=42 rms=5.76e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cpu | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cpu | fp32 | n=511 | A1-opt | analytic | **NO_CONVERGE** | 1.00e+00 | matrix-free analytic JVP Newton-Krylov; iters=0 krylov=165 rms=5.78e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common cr |
| C07 | solver | cpu | fp32 | n=511 | A1-direct | analytic | **NO_CONVERGE** | 3.22e-08 | explicit analytic tridiag direct Newton contrast; iters=7 krylov=0 rms=7.40e-02 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the  |
| C07 | solver | cpu | fp32 | n=511 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=160 rms=5.78e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common |
| C07 | solver | cpu | fp32 | n=511 | A3 | ad | **NO_CONVERGE** | 3.22e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=7 krylov=0 rms=7.40e-02 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge  |
| C07 | solver | cpu | fp32 | n=511 | A4 | ad | **NO_CONVERGE** | 1.00e+00 | matrix-free torch.func.jvp Newton-Krylov; iters=0 krylov=185 rms=5.78e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common  |
| C07 | solver | cuda | fp64 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=511 | A1-opt | analytic | **NO_CONVERGE** | 1.00e+00 | matrix-free analytic JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00); solver did not c |
| C07 | solver | cuda | fp32 | n=511 | A1-direct | analytic | **NO_CONVERGE** | 3.22e-08 | explicit analytic tridiag direct Newton contrast; iters=7 krylov=0 rms=7.40e-02 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under  |
| C07 | solver | cuda | fp32 | n=511 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.52e+00); solver did no |
| C07 | solver | cuda | fp32 | n=511 | A3 | ad | **NO_CONVERGE** | 3.22e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=7 krylov=0 rms=7.40e-02 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cuda | fp32 | n=511 | A4 | ad | **NO_CONVERGE** | 1.00e+00 | matrix-free torch.func.jvp Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00); solver did not |
| C07 | solver | cuda | fp32 | n=511 | A5 | ad | **NO_CONVERGE** | 1.00e+00 | A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00 |
| C07 | solver | cpu | fp64 | n=2047 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=130 rms=4.16e+01 kb=scipy tol=1e-08 fail=scipy gmres info=10; solver did not converge under the common |
| C07 | solver | cpu | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cpu | fp32 | n=2047 | A1-opt | analytic | **NO_CONVERGE** | 1.00e+00 | matrix-free analytic JVP Newton-Krylov; iters=0 krylov=210 rms=5.78e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common cr |
| C07 | solver | cpu | fp32 | n=2047 | A1-direct | analytic | **NO_CONVERGE** | 1.26e-04 | explicit analytic tridiag direct Newton contrast; iters=7 krylov=0 rms=1.16e+00 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge under the  |
| C07 | solver | cpu | fp32 | n=2047 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=228 rms=5.78e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common |
| C07 | solver | cpu | fp32 | n=2047 | A3 | ad | **NO_CONVERGE** | 1.26e-04 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=7 krylov=0 rms=1.16e+00 kb=scipy tol=1e-03 fail=line search rejected; solver did not converge  |
| C07 | solver | cpu | fp32 | n=2047 | A4 | ad | **NO_CONVERGE** | 1.00e+00 | matrix-free torch.func.jvp Newton-Krylov; iters=0 krylov=210 rms=5.78e+01 kb=scipy tol=1e-03 fail=scipy gmres info=10; solver did not converge under the common  |
| C07 | solver | cuda | fp64 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp64 | n=2047 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=19 rms=4.16e+01 kb=torch_gpu tol=1e-08 fail=torch gmres did not converge (res=2.26e-03); solver did no |
| C07 | solver | cuda | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=2047 | A1-opt | analytic | **NO_CONVERGE** | 1.00e+00 | matrix-free analytic JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=3.24e+01); solver did not c |
| C07 | solver | cuda | fp32 | n=2047 | A1-direct | analytic | **NO_CONVERGE** | 4.85e-01 | explicit analytic tridiag direct Newton contrast; iters=39 krylov=0 rms=4.16e+01 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under |
| C07 | solver | cuda | fp32 | n=2047 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=5.63e+01); solver did no |
| C07 | solver | cuda | fp32 | n=2047 | A3 | ad | **NO_CONVERGE** | 4.85e-01 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=39 krylov=0 rms=4.16e+01 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conv |
| C07 | solver | cuda | fp32 | n=2047 | A4 | ad | **NO_CONVERGE** | 1.00e+00 | matrix-free torch.func.jvp Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=3.24e+01); solver did not |
| C07 | solver | cuda | fp32 | n=2047 | A5 | ad | **NO_CONVERGE** | 1.00e+00 | A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=3.24e+01 |
| C08 | local_jvp | cpu | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.64e-01 | rel_err=1.640e-01 > tol=1.0e-01 |
| C08 | local_jvp | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.64e-01 | rel_err=1.640e-01 > tol=1.0e-01 |
| C08 | local_jvp | cpu | fp64 | B=262144 | A2 | fd | **FAIL_ACC** | 2.30e-03 | rel_err=2.305e-03 > tol=1.0e-06 |
| C08 | local_jvp | cuda | fp64 | B=262144 | A2 | fd | **FAIL_ACC** | 2.30e-03 | rel_err=2.305e-03 > tol=1.0e-06 |
| C08 | assembly | cpu | fp32 | N=48(dof=144) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cpu | fp32 | N=48(dof=144) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=48(dof=144) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=48(dof=144) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=48(dof=144) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=48(dof=144) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cpu | fp32 | N=384(dof=1152) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cpu | fp32 | N=384(dof=1152) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=384(dof=1152) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=384(dof=1152) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=384(dof=1152) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=384(dof=1152) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cpu | fp32 | N=3072(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cpu | fp32 | N=3072(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | matfree_action | cpu | fp32 | N=3072(dof=9216) | A2 | fd | **FAIL_ACC** | 1.43e-01 | rel_err=1.434e-01 > tol=1.0e-01 |
| C08 | assembly | cuda | fp64 | N=3072(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=3072(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=3072(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=3072(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | matfree_action | cuda | fp32 | N=3072(dof=9216) | A2 | fd | **FAIL_ACC** | 1.43e-01 | rel_err=1.434e-01 > tol=1.0e-01 |
| C08 | assembly | cpu | fp32 | N=12288(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cpu | fp32 | N=12288(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | matfree_action | cpu | fp32 | N=12288(dof=36864) | A2 | fd | **FAIL_ACC** | 1.03e-01 | rel_err=1.032e-01 > tol=1.0e-01 |
| C08 | assembly | cuda | fp64 | N=12288(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=12288(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=12288(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=12288(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | matfree_action | cuda | fp32 | N=12288(dof=36864) | A2 | fd | **FAIL_ACC** | 1.03e-01 | rel_err=1.032e-01 > tol=1.0e-01 |
| C08 | solver_direct | cpu | fp32 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cpu | fp32 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cpu | fp32 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cpu | fp32 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp64 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp64 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp64 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp64 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp32 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp32 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp32 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp32 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cpu | fp32 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cpu | fp32 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cpu | fp32 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cpu | fp32 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp64 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp64 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp64 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp64 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp32 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp32 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp32 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp32 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cpu | fp64 | N=64(dof=192,steps=205) | A4 | ad | **TIMEOUT** | 6.66e-16 | device dense solve + colored-seed vmap(jvp); tol=1e-11 |
| C08 | solver_matfree | cpu | fp64 | N=64(dof=192,steps=205) | A4-orig | ad | **TIMEOUT** | 1.02e-12 | repo scipy gmres + jvp matrixfree; tol=1e-11 |
| C08 | solver_direct | cpu | fp32 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cpu | fp32 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cpu | fp32 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cpu | fp32 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp64 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp64 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp64 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp64 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp32 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp32 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp32 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp32 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C09 | field_jvp | cpu | fp32 | N=4(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=4(dof=192) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=4(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=4(dof=192) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=4(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=4(dof=192) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=8(dof=1536) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=8(dof=1536) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=8(dof=1536) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=8(dof=1536) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=8(dof=1536) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=8(dof=1536) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=12(dof=5184) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=12(dof=5184) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=12(dof=5184) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=12(dof=5184) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=12(dof=5184) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=12(dof=5184) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=16(dof=12288) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=16(dof=12288) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=16(dof=12288) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=16(dof=12288) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=16(dof=12288) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=16(dof=12288) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=24(dof=41472) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cpu | fp32 | N=24(dof=41472) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=24(dof=41472) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=24(dof=41472) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=24(dof=41472) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=24(dof=41472) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | solver | cpu | fp32 | N=4(dof=192,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cpu | fp32 | N=4(dof=192,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=4(dof=192,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=4(dof=192,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=4(dof=192,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=4(dof=192,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cpu | fp32 | N=8(dof=1536,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cpu | fp32 | N=8(dof=1536,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=8(dof=1536,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=8(dof=1536,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=8(dof=1536,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=8(dof=1536,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cpu | fp32 | N=12(dof=5184,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cpu | fp32 | N=12(dof=5184,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=12(dof=5184,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=12(dof=5184,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=12(dof=5184,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=12(dof=5184,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cpu | fp32 | N=16(dof=12288,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cpu | fp32 | N=16(dof=12288,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=16(dof=12288,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=16(dof=12288,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=16(dof=12288,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=16(dof=12288,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C10 | local_op_phys | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cpu | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cpu | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cpu | fp64 | B=65536 | A2 | fd | **FAIL_ACC** | 1.32e-02 | rel_err=1.324e-02 > tol=1.0e-06 |
| C10 | local_op_hllc | cpu | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cuda | fp64 | B=65536 | A2 | fd | **FAIL_ACC** | 1.32e-02 | rel_err=1.324e-02 > tol=1.0e-06 |
| C10 | local_op_hllc | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cpu | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_hllc | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cpu | fp32 | N=24(dof=216) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cpu | fp32 | N=24(dof=216) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=24(dof=216) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=24(dof=216) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cpu | fp32 | N=192(dof=1728) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cpu | fp32 | N=192(dof=1728) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=192(dof=1728) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=192(dof=1728) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cpu | fp32 | N=1536(dof=13824) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cpu | fp32 | N=1536(dof=13824) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=1536(dof=13824) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=1536(dof=13824) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cpu | fp32 | N=8192(dof=73728) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cpu | fp32 | N=8192(dof=73728) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=8192(dof=73728) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=8192(dof=73728) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C11 | local_jet | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=32 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=32 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=256 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=256 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=1024 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=1024 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=4096 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=4096 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=16384 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=16384 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=65536 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=65536 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cpu | fp32 | B=262144 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=262144 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | solver | cpu | fp32 | P2_N=12(dof=36,steps=17) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P2_N=12(dof=36,steps=17) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=12(dof=36,steps=17) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=12(dof=36,steps=17) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=12(dof=36,steps=17) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=12(dof=36,steps=17) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P2_N=24(dof=72,steps=34) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P2_N=24(dof=72,steps=34) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=24(dof=72,steps=34) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=24(dof=72,steps=34) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=24(dof=72,steps=34) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=24(dof=72,steps=34) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P2_N=48(dof=144,steps=67) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P2_N=48(dof=144,steps=67) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=48(dof=144,steps=67) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=48(dof=144,steps=67) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=48(dof=144,steps=67) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=48(dof=144,steps=67) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P3_N=12(dof=48,steps=24) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P3_N=12(dof=48,steps=24) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=12(dof=48,steps=24) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=12(dof=48,steps=24) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=12(dof=48,steps=24) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=12(dof=48,steps=24) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P3_N=24(dof=96,steps=47) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P3_N=24(dof=96,steps=47) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=24(dof=96,steps=47) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=24(dof=96,steps=47) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=24(dof=96,steps=47) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=24(dof=96,steps=47) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P3_N=48(dof=192,steps=94) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P3_N=48(dof=192,steps=94) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=48(dof=192,steps=94) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=48(dof=192,steps=94) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=48(dof=192,steps=94) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=48(dof=192,steps=94) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P3_N=192(dof=768,steps=374) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cpu | fp32 | P3_N=192(dof=768,steps=374) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=192(dof=768,steps=374) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=192(dof=768,steps=374) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=192(dof=768,steps=374) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=192(dof=768,steps=374) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C12 | spectral_scan | cpu | fp32 | K=17x17(pts=3468) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cpu | fp32 | K=17x17(pts=3468) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp64 | K=17x17(pts=3468) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp64 | K=17x17(pts=3468) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp32 | K=17x17(pts=3468) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp32 | K=17x17(pts=3468) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cpu | fp32 | K=33x33(pts=13068) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cpu | fp32 | K=33x33(pts=13068) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp64 | K=33x33(pts=13068) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp64 | K=33x33(pts=13068) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp32 | K=33x33(pts=13068) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp32 | K=33x33(pts=13068) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C13 | field_jvp | cpu | fp32 | N=16(cuts=70) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cpu | fp32 | N=16(cuts=70) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=16(cuts=70) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=16(cuts=70) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=16(cuts=70) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=16(cuts=70) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cpu | fp32 | N=16(dof=2304) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cpu | fp32 | N=16(dof=2304) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=16(dof=2304) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=16(dof=2304) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=16(dof=2304) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=16(dof=2304) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cpu | fp32 | N=32(cuts=138) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cpu | fp32 | N=32(cuts=138) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=32(cuts=138) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=32(cuts=138) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=32(cuts=138) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=32(cuts=138) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cpu | fp32 | N=32(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cpu | fp32 | N=32(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=32(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=32(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=32(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=32(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cpu | fp32 | N=64(cuts=276) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cpu | fp32 | N=64(cuts=276) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=64(cuts=276) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=64(cuts=276) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=64(cuts=276) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=64(cuts=276) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cpu | fp32 | N=64(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cpu | fp32 | N=64(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=64(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=64(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=64(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=64(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cpu | fp32 | N=128(cuts=548) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cpu | fp32 | N=128(cuts=548) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=128(cuts=548) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=128(cuts=548) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=128(cuts=548) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=128(cuts=548) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cpu | fp32 | N=128(dof=147456) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cpu | fp32 | N=128(dof=147456) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=128(dof=147456) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=128(dof=147456) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=128(dof=147456) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=128(dof=147456) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C14 | local_op | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 3.92e-01 | rel_err=3.924e-01 > tol=1.0e-01 |
| C14 | local_op | cpu | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 3.92e-01 | rel_err=3.924e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 5.05e-01 | rel_err=5.053e-01 > tol=1.0e-01 |
| C14 | local_op | cpu | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 5.05e-01 | rel_err=5.053e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 4.67e-01 | rel_err=4.669e-01 > tol=1.0e-01 |
| C14 | local_op | cpu | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 4.67e-01 | rel_err=4.669e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 4.55e-01 | rel_err=4.552e-01 > tol=1.0e-01 |
| C14 | local_op | cpu | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 4.55e-01 | rel_err=4.552e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 4.59e-01 | rel_err=4.589e-01 > tol=1.0e-01 |
| C14 | local_op | cpu | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 4.59e-01 | rel_err=4.589e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 4.56e-01 | rel_err=4.564e-01 > tol=1.0e-01 |
| C14 | local_op | cpu | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 4.56e-01 | rel_err=4.564e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cpu | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 4.58e-01 | rel_err=4.583e-01 > tol=1.0e-01 |
| C14 | local_op | cpu | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 4.58e-01 | rel_err=4.583e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cpu | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cpu | fp32 | div=20(steps=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cpu | fp32 | div=20(steps=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=20(steps=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=20(steps=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cpu | fp32 | div=40(steps=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cpu | fp32 | div=40(steps=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=40(steps=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=40(steps=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cpu | fp32 | div=80(steps=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cpu | fp32 | div=80(steps=96) | A1-opt | analytic | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; FP32 Newton tol=1e-6 (fp64=1e-12) |
| C14 | solver | cpu | fp32 | div=80(steps=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cpu | fp32 | div=80(steps=96) | A4-rev | ad | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; FP32 Newton tol=1e-6 (fp64=1e-12) |
| C14 | solver | cpu | fp32 | div=80(steps=96) | A4-fwd | ad | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; FP32 Newton tol=1e-6 (fp64=1e-12) |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A1-opt | analytic | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; FP32 Newton tol=1e-6 (fp64=1e-12) |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A4-rev | ad | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; FP32 Newton tol=1e-6 (fp64=1e-12) |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A4-fwd | ad | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; FP32 Newton tol=1e-6 (fp64=1e-12) |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A1-opt-c | analytic | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; torch.compile(A1-opt); FP32 Newton tol=1e-6 (fp64=1e-12) |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A5 | ad | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; A5=compile(vmap(jacrev)); FP32 Newton tol=1e-6 (fp64=1e-12) |
| C15 | local_op | cpu | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cpu | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=64 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=64 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=64 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=64 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=64 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=64 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cpu | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C16 | local_jvp | cpu | fp32 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cpu | fp32 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cpu | fp32 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cpu | fp64 | n8_B=512 | A1-orig | analytic | **TIMEOUT** | 1.55e-16 | single probe 26.73s > max_single=15s |
| C16 | local_jvp | cpu | fp64 | n8_B=512 | A4-Jrev | ad | **TIMEOUT** | 6.20e-16 | full Jacobian vmap(jacrev) then matvec (matrix-form contrast) |
| C16 | local_jvp | cpu | fp32 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cpu | fp64 | n8_B=2048 | A1-orig | analytic | **TIMEOUT** | 2.51e-16 | single probe 93.51s > max_single=15s |
| C16 | local_jvp | cpu | fp64 | n8_B=2048 | A4-Jrev | ad | **OOM** | NA | host RAM OOM guard: vmap(jacrev) B=2048 d_in=122 d_out=122 bare_jac=243.9MB |
| C16 | local_jvp | cpu | fp32 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cpu | fp32 | n8_B=2048 | A4-Jrev | ad | **OOM** | NA | host RAM OOM guard: vmap(jacrev) B=2048 d_in=122 d_out=122 bare_jac=121.9MB |
| C16 | local_jvp | cuda | fp64 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=2048 | A4-Jrev | ad | **ERROR** | NA | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug  |
| C16 | local_jvp | cuda | fp32 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=2048 | A4-Jrev | ad | **ERROR** | NA | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug  |
| C16 | solver | cpu | fp64 | n=6(N=34,cloud=36) | A2 | fd | **TIMEOUT** | 2.22e-13 | single probe 20.47s > max_single=15s |
| C16 | solver | cpu | fp32 | n=6(N=34,cloud=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cpu | fp32 | n=6(N=34,cloud=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=6(N=34,cloud=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=6(N=34,cloud=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=6(N=34,cloud=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=6(N=34,cloud=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cpu | fp32 | n=8(N=61,cloud=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cpu | fp32 | n=8(N=61,cloud=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=8(N=61,cloud=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=8(N=61,cloud=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=8(N=61,cloud=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=8(N=61,cloud=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cpu | fp64 | n=12(N=139,cloud=144) | A1-opt | analytic | **TIMEOUT** | 3.13e-13 | single probe 50.70s > max_single=15s |
| C16 | solver | cpu | fp64 | n=12(N=139,cloud=144) | A2 | fd | **TIMEOUT** | 3.15e-13 | single probe 103.36s > max_single=15s |
| C16 | solver | cpu | fp64 | n=12(N=139,cloud=144) | A4 | ad | **TIMEOUT** | 3.13e-13 | single probe 72.53s > max_single=15s |
| C16 | solver | cpu | fp32 | n=12(N=139,cloud=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cpu | fp32 | n=12(N=139,cloud=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=12(N=139,cloud=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=12(N=139,cloud=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=12(N=139,cloud=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=12(N=139,cloud=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cpu | fp64 | n=16(N=249,cloud=256) | A1-opt | analytic | **TIMEOUT** | 6.21e-12 | single probe 102.93s > max_single=15s |
| C16 | solver | cpu | fp64 | n=16(N=249,cloud=256) | A2 | fd | **TIMEOUT** | 6.21e-12 | single probe 116.77s > max_single=15s |
| C16 | solver | cpu | fp64 | n=16(N=249,cloud=256) | A3-orig | ad | **TIMEOUT** | 4.92e-25 | single probe 21.51s > max_single=15s |
| C16 | solver | cpu | fp64 | n=16(N=249,cloud=256) | A4 | ad | **TIMEOUT** | 6.21e-12 | single probe 164.32s > max_single=15s |
| C16 | solver | cpu | fp32 | n=16(N=249,cloud=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cpu | fp32 | n=16(N=249,cloud=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=16(N=249,cloud=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=16(N=249,cloud=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=16(N=249,cloud=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=16(N=249,cloud=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C17 | local_jvp | cpu | fp32 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cpu | fp32 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cpu | fp32 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cpu | fp64 | n8_B=512 | A1-orig | analytic | **TIMEOUT** | 1.57e-15 | single probe 18.45s > max_single=15s |
| C17 | local_jvp | cpu | fp64 | n8_B=512 | A4-Jrev | ad | **TIMEOUT** | 1.15e-15 | full Jacobian vmap(jacrev) then matvec (matrix-form contrast) |
| C17 | local_jvp | cpu | fp32 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cpu | fp64 | n8_B=2048 | A1-orig | analytic | **TIMEOUT** | 1.71e-15 | single probe 38.71s > max_single=15s |
| C17 | local_jvp | cpu | fp64 | n8_B=2048 | A4-Jrev | ad | **OOM** | NA | host RAM OOM guard: vmap(jacrev) B=2048 d_in=128 d_out=128 bare_jac=268.4MB |
| C17 | local_jvp | cpu | fp32 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cpu | fp32 | n8_B=2048 | A4-Jrev | ad | **OOM** | NA | host RAM OOM guard: vmap(jacrev) B=2048 d_in=128 d_out=128 bare_jac=134.2MB |
| C17 | local_jvp | cuda | fp64 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=2048 | A4-Jrev | ad | **ERROR** | NA | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug  |
| C17 | local_jvp | cuda | fp32 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=2048 | A4-Jrev | ad | **ERROR** | NA | RuntimeError: NVML_SUCCESS == DriverAPI::get()->nvmlInit_v2_() INTERNAL ASSERT FAILED at "/pytorch/c10/cuda/CUDACachingAllocator.cpp":1135, please report a bug  |
| C17 | solver | cpu | fp32 | n=6(N=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cpu | fp32 | n=6(N=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=6(N=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=6(N=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=6(N=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=6(N=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cpu | fp32 | n=8(N=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cpu | fp32 | n=8(N=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=8(N=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=8(N=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=8(N=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=8(N=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cpu | fp64 | n=12(N=144) | A4 | ad | **TIMEOUT** | 2.89e-13 | single probe 16.68s > max_single=15s |
| C17 | solver | cpu | fp32 | n=12(N=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cpu | fp32 | n=12(N=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=12(N=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=12(N=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=12(N=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=12(N=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cpu | fp64 | n=16(N=256) | A1-opt | analytic | **TIMEOUT** | 2.26e-13 | single probe 30.97s > max_single=15s |
| C17 | solver | cpu | fp32 | n=16(N=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cpu | fp32 | n=16(N=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=16(N=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=16(N=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=16(N=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=16(N=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C18 | local_jvp | cpu | fp32 | s0_B=4 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=4 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cpu | fp32 | s0_B=16 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=16 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cpu | fp32 | s0_B=64 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=64 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cpu | fp64 | s0_B=256 | A1-orig | analytic | **TIMEOUT** | 3.52e-16 | single probe 24.11s > max_single=15s |
| C18 | local_jvp | cpu | fp32 | s0_B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cpu | fp64 | s0_B=1024 | A1-orig | analytic | **TIMEOUT** | 2.96e-16 | single probe 71.40s > max_single=15s |
| C18 | local_jvp | cpu | fp32 | s0_B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cpu | fp32 | s=0(P=20,V=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cpu | fp32 | s=0(P=20,V=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=0(P=20,V=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=0(P=20,V=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cpu | fp32 | s=1(P=80,V=42) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cpu | fp32 | s=1(P=80,V=42) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=1(P=80,V=42) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=1(P=80,V=42) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cpu | fp32 | s=2(P=320,V=162) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cpu | fp32 | s=2(P=320,V=162) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=2(P=320,V=162) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=2(P=320,V=162) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C19 | assembly | cpu | fp32 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cpu | fp32 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cpu | fp32 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C20 | local_op | cpu | fp32 | n16_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp64 | n16_B=16384 | A3-orig | ad | **TIMEOUT** | 1.29e-16 | single probe 17.25s > max_single=15s |
| C20 | local_op | cpu | fp32 | n16_B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp64 | n16_B=32768 | A3-orig | ad | **TIMEOUT** | 1.29e-16 | single probe 34.88s > max_single=15s |
| C20 | local_op | cpu | fp32 | n16_B=32768 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cpu | fp32 | n16_B=32768 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | solver | cpu | fp32 | n=4(2n=8,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cpu | fp32 | n=4(2n=8,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=4(2n=8,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=4(2n=8,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=4(2n=8,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=4(2n=8,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cpu | fp32 | n=16(2n=32,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cpu | fp32 | n=16(2n=32,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=16(2n=32,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=16(2n=32,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=16(2n=32,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=16(2n=32,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cpu | fp32 | n=64(2n=128,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cpu | fp32 | n=64(2n=128,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=64(2n=128,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=64(2n=128,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=64(2n=128,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=64(2n=128,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cpu | fp32 | n=128(2n=256,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cpu | fp32 | n=128(2n=256,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=128(2n=256,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=128(2n=256,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=128(2n=256,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=128(2n=256,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | coupling_regime | cpu | fp64 | n=16,beta=2 | part-none | analytic | **NO_CONVERGE** | NA | RuntimeError: did not converge (partitioned divergence or iteration cap) |
| C20 | coupling_regime | cpu | fp64 | n=16,beta=12 | part-none | analytic | **NO_CONVERGE** | NA | RuntimeError: did not converge (partitioned divergence or iteration cap) |
