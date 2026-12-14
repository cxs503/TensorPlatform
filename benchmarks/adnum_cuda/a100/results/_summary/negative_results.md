# Negative Results & Toolchain Boundaries (NVIDIA A100-PCIE-40GB CUDA, CUDA-only lane)

- Total non-OK rows: **2383**
- Distinct `compile_failures`: **2241**
- Breakdown by status: `ERROR`=895, `FAIL_ACC`=72, `NO_CONVERGE`=58, `OOM`=4, `UNSUPPORTED`=1354

## 1. Compile Failures (`torch.compile` / Inductor / Dynamo)

| Case | Failure Detail |
|---|---|
| C01 | `cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C01 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C01 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C01 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda: compile(vmap(grad_and_value(grad(W)))): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda: compile(vmap(jacfwd(grad(W)))): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda: torch.compile: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C01 | `cuda: vmap(compile(grad_and_value(grad(W)))): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C02 | `cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C02 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C02 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C02 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda: compile(element_energy_response[forward]): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda: compile(element_energy_response[reverse]): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda: torch.compile(analytic_fk): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C02 | `cuda: vmap(compile(jacfwd(grad(W)))): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expec` |
| C02 | `cuda: vmap(compile(jacrev(grad(W)))): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [assembly/fp32/E=24(dof=60)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=24(dof=60)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [assembly/fp32/E=24(dof=60)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=24(dof=60)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [assembly/fp32/E=384(dof=780)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=384(dof=780)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=384(dof=780)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [assembly/fp32/E=384(dof=780)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=384(dof=780)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [assembly/fp32/E=768(dof=1548)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=768(dof=1548)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=768(dof=1548)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [assembly/fp32/E=768(dof=1548)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=768(dof=1548)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [assembly/fp32/E=96(dof=204)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=96(dof=204)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [assembly/fp32/E=96(dof=204)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp32/E=96(dof=204)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [assembly/fp64/E=24(dof=60)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=24(dof=60)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [assembly/fp64/E=24(dof=60)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=24(dof=60)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [assembly/fp64/E=384(dof=780)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=384(dof=780)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=384(dof=780)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [assembly/fp64/E=384(dof=780)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=384(dof=780)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [assembly/fp64/E=768(dof=1548)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=768(dof=1548)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=768(dof=1548)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [assembly/fp64/E=768(dof=1548)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=768(dof=1548)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [assembly/fp64/E=96(dof=204)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=96(dof=204)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [assembly/fp64/E=96(dof=204)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [assembly/fp64/E=96(dof=204)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=1024/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=1024/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=16384/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=16384/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=256/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=256/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=262144/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=262144/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=32/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=32/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=4096/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=4096/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=65536/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp32/B=65536/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=1024/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=1024/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=16384/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=16384/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=256/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=256/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=262144/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=262144/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=32/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=32/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=32/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=32/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=32/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=32/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacrev)): AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=4096/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=4096/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5-fwd] cuda_graph: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=65536/A5-fwd] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5-fwd] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5-rev] cuda_graph: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op/fp64/B=65536/A5-rev] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5-rev] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] cuda_graph: AcceleratorError: CUDA error: operation failed due to a previous error during capture` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=24(dof=60)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=24(dof=60)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [solver/fp32/E=24(dof=60)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=24(dof=60)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [solver/fp32/E=288(dof=588)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=288(dof=588)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=288(dof=588)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [solver/fp32/E=288(dof=588)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=288(dof=588)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [solver/fp32/E=576(dof=1164)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=576(dof=1164)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=576(dof=1164)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [solver/fp32/E=576(dof=1164)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=576(dof=1164)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [solver/fp32/E=96(dof=204)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=96(dof=204)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [solver/fp32/E=96(dof=204)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp32/E=96(dof=204)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [solver/fp64/E=24(dof=60)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=24(dof=60)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=24(dof=60)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [solver/fp64/E=24(dof=60)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=24(dof=60)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [solver/fp64/E=288(dof=588)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=288(dof=588)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=288(dof=588)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [solver/fp64/E=288(dof=588)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=288(dof=588)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [solver/fp64/E=576(dof=1164)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=576(dof=1164)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=576(dof=1164)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [solver/fp64/E=576(dof=1164)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=576(dof=1164)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C03 | `cuda [solver/fp64/E=96(dof=204)/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=96(dof=204)/A5] A5-fwd[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=96(dof=204)/A5] A5-fwd[cuda_graph]: RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C03 | `cuda [solver/fp64/E=96(dof=204)/A5] A5-rev[compile(static)]: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C03 | `cuda [solver/fp64/E=96(dof=204)/A5] A5-rev[cuda_graph]: NotImplementedError: Cannot access storage of TensorWrapper` |
| C04 | `cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp64/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp64/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda [local_op_elastic/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda [local_op_elastic/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C04 | `cuda [local_op_elastic/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C04 | `cuda: compile(vmap(jacfwd)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda: compile(vmap(jacrev)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda: torch.compile(tang_opt): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C04 | `cuda: vmap(compile(jacfwd(single))): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expec` |
| C04 | `cuda: vmap(compile(jacrev(single))): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C05 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C05 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C05 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda: compile(jacfwd(force)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda: compile(jacrev(force)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda: compile(jacrev(grad(energy))): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C05 | `cuda: torch.compile(tangent_single_opt): TorchRuntimeError: RuntimeError when making fake tensor call` |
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
| C10 | `cuda [local_op_phys/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C10 | `cuda [local_op_phys/fp32/B=32/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C10 | `cuda [local_op_phys/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C10 | `cuda [local_op_phys_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C10 | `cuda [local_op_phys_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C10 | `cuda [local_op_phys_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda [local_op_phys_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda: compile(jvp(dg_rhs_fast)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C10 | `cuda: compile(jvp(rk3_step)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_bgk/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_bgk_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp64/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp64/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C12 | `cuda [local_op_mrt/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda [local_op_mrt_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda: compile(jvp(collide_stream)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda: compile(vmap(jacrev(feq))): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C12 | `cuda: vmap(compile(jacrev(feq))): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C14 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C14 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C14 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda: compile(vmap(jacfwd)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda: compile(vmap(jacrev)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda: torch.compile(hertz_tangent_opt): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C14 | `cuda: vmap(compile(jacfwd(single))): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expec` |
| C14 | `cuda: vmap(compile(jacrev(single))): RuntimeError: Cannot access data pointer of Tensor that doesn't have storage` |
| C15 | `cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C15 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp32/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp32/B=64/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=64/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=64/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=64/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=64/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp32/B=64/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp32/B=64/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp64/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C15 | `cuda [solver/fp64/B=64/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=64/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=64/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=64/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=64/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C15 | `cuda [solver/fp64/B=64/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C15 | `cuda [solver/fp64/B=64/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C16 | `cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] cuda_graph: OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.42 GiB is free. Including non-PyTorch memory, this process has 33.05 GiB memory in use. Of the allocated memory 23.89 GiB` |
| C16 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] cuda_graph: OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 5.48 GiB is free. Including non-PyTorch memory, this process has 34.00 GiB memory in use. Of the allocated memory 32.35 GiB` |
| C16 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(dynamic): OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.51 GiB is free. Including non-PyTorch memory, this process has 32.97 GiB memory in use. Of the allocated memory 31.36 GiB` |
| C16 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] torch.compile(static): OutOfMemoryError: CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.44 GiB is free. Including non-PyTorch memory, this process has 33.04 GiB memory in use. Of the allocated memory 31.35 GiB` |
| C17 | `cuda [local_jvp/fp32/n8_B=2048/A5-Jrev] cuda_graph: OutOfMemoryError: CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.30 GiB is free. Including non-PyTorch memory, this process has 33.17 GiB memory in use. Of the allocated memory 20.58 GiB` |
| C17 | `cuda [local_jvp/fp64/n8_B=2048/A5-Jrev] cuda_graph: OutOfMemoryError: CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capacity of 39.49 GiB of which 5.43 GiB is free. Including non-PyTorch memory, this process has 34.00 GiB memory in use. Of the allocated memory 33.33 GiB` |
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
| C19 | `cuda [local_op/fp32/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp32/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp32/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp32/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp32/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp32/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp32/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp32/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp32/B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp32/B=32/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp32/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp32/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp32/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp32/B=65536/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp64/B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp64/B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp64/B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp64/B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp64/B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp64/B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp64/B=262144/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=262144/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp64/B=262144/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp64/B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp64/B=32/A5] cuda_graph(vmap(jacrev)): RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C19 | `cuda [local_op/fp64/B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp64/B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op/fp64/B=65536/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=65536/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C19 | `cuda [local_op/fp64/B=65536/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C19 | `cuda [local_op_scalar/fp32/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp32/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=262144/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=262144/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=262144/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=65536/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=65536/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C19 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda [local_op_scalar/fp64/B=65536/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda: compile(vmap(jacfwd)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda: compile(vmap(jacrev)): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda: torch.compile(a1_opt_solve): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C19 | `cuda: vmap(compile(jacfwd(single))): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expec` |
| C19 | `cuda: vmap(compile(jacrev(single))): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp32/n16_B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp32/n16_B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp32/n16_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=256/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp32/n16_B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp32/n16_B=32/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=32/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp32/n16_B=32/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp32/n16_B=32768/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp32/n16_B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp64/n16_B=1024/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp64/n16_B=16384/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp64/n16_B=256/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=256/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=256/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=256/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=256/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=256/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=256/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=256/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp64/n16_B=256/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp64/n16_B=32/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=32/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp64/n16_B=32768/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A1-opt-c] cuda_graph: RuntimeError: Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned. Please use tensor.pin_memory() or allocate the tensor with pin_memory=True.` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A1-opt-c] torch.compile(dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A1-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A5] compile(vmap(jacfwd), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A5] compile(vmap(jacfwd), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A5] compile(vmap(jacrev), dynamic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A5] compile(vmap(jacrev), static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A5] cuda_graph(vmap(jacfwd)): RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradComposite.cpp":23, please report a bug to PyTorch. Expected this function to` |
| C20 | `cuda [local_op/fp64/n16_B=4096/A5] cuda_graph(vmap(jacrev)): NotImplementedError: Cannot access storage of TensorWrapper` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32768/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32768/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32768/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32768/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=32768/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp32/n16_B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=1024/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=1024/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=1024/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=1024/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=1024/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=16384/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=16384/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=16384/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=16384/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=16384/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=256/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=256/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=256/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=256/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=256/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32768/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32768/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32768/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32768/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=32768/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=4096/A0g-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=4096/A1g-opt-c] torch.compile(static): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=4096/A5g-rev] cuda_graph(fwd+bwd): RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=4096/A5g-rev] torch.compile(dynamic)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda [local_op_scalar/fp64/n16_B=4096/A5g-rev] torch.compile(static)+autograd.grad: TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda: torch.compile(jacfwd): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda: torch.compile(jacobian_analytic): TorchRuntimeError: RuntimeError when making fake tensor call` |
| C20 | `cuda: torch.compile(jacrev): TorchRuntimeError: RuntimeError when making fake tensor call` |

## 2. All Non-OK Benchmark Rows (`OOM` / `FAIL_ACC` / `NO_CONVERGE` / `TIMEOUT` / `UNSUPPORTED` / `ERROR`)

| Case | Kind | Device | Dtype | Size | Method | Cls | Status | Rel Err | Note |
|---|---|---|---|---|---|---|---|---:|---|
| C01 | local_op_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | local_op | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | local_op | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C01 | local_op_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C01 | local_op_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C01 | assembly | cuda | fp64 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=31 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=31 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp64 | n=31 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=31 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=31 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=31 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=31 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp32 | n=31 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=31 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=31 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp64 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=63 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=63 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp64 | n=63 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=63 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=63 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=63 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=63 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp32 | n=63 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=63 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=63 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp64 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=127 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=127 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp64 | n=127 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=127 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=127 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=127 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=127 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp32 | n=127 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=127 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=127 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp64 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=511 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=511 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp64 | n=511 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=511 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=511 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp32 | n=511 | A0 | primal | **FAIL_ACC** | 2.60e-03 | rel_err=2.601e-03 > tol=1.0e-03 |
| C01 | assembly | cuda | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=511 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=511 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp32 | n=511 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=511 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=511 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp64 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=2047 | A2 | fd | **FAIL_ACC** | 1.14e-05 | rel_err=1.139e-05 > tol=1.0e-06; 3-color central FD (matches repo fd_color) |
| C01 | assembly | cuda | fp64 | n=2047 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp64 | n=2047 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp64 | n=2047 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=2047 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp64 | n=2047 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | assembly | cuda | fp32 | n=2047 | A0 | primal | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-03 |
| C01 | assembly | cuda | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=2047 | A1-opt | analytic | **FAIL_ACC** | 5.74e-02 | rel_err=5.743e-02 > tol=1.0e-02 |
| C01 | assembly | cuda | fp32 | n=2047 | A2 | fd | **FAIL_ACC** | 1.14e-01 | rel_err=1.139e-01 > tol=1.0e-01; 3-color central FD (matches repo fd_color) |
| C01 | assembly | cuda | fp32 | n=2047 | A3-orig | ad | **UNSUPPORTED** | NA | repo colored('ad') calls .numpy() + scipy.sparse CSC (CPU FP64 only) |
| C01 | assembly | cuda | fp32 | n=2047 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | assembly | cuda | fp32 | n=2047 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=2047 | A4-fwd | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | assembly | cuda | fp32 | n=2047 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp64 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp64 | n=31 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp64 | n=31 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp64 | n=31 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=31 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp32 | n=31 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp32 | n=31 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp64 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp64 | n=63 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp64 | n=63 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp64 | n=63 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=63 | A1-opt | analytic | **NO_CONVERGE** | 3.70e-08 | iters=8(ref=7) rms=1.88e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=63 | A1-frozen | analytic | **NO_CONVERGE** | 2.61e-07 | frozen-tangent Picard contrast (non-quadratic convergence); iters=14(ref=7) rms=1.16e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the com |
| C01 | solver | cuda | fp32 | n=63 | A2 | fd | **NO_CONVERGE** | 7.00e-08 | 3-color central FD tangent; iters=6(ref=7) rms=1.87e-03 asym=7.5e-06 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=63 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp32 | n=63 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp32 | n=63 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp64 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp64 | n=127 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp64 | n=127 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp64 | n=127 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=127 | A1-opt | analytic | **NO_CONVERGE** | 3.26e-08 | iters=8(ref=7) rms=7.33e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=127 | A1-frozen | analytic | **NO_CONVERGE** | 1.68e-06 | frozen-tangent Picard contrast (non-quadratic convergence); iters=13(ref=7) rms=7.47e-03 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the com |
| C01 | solver | cuda | fp32 | n=127 | A2 | fd | **NO_CONVERGE** | 2.31e-07 | 3-color central FD tangent; iters=6(ref=7) rms=7.18e-03 asym=7.5e-06 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=127 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp32 | n=127 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp32 | n=127 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp64 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp64 | n=511 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp64 | n=511 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp64 | n=511 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=511 | A1-opt | analytic | **NO_CONVERGE** | 3.50e-05 | iters=5(ref=7) rms=1.18e-01 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=511 | A1-frozen | analytic | **NO_CONVERGE** | 4.60e-07 | frozen-tangent Picard contrast (non-quadratic convergence); iters=18(ref=7) rms=1.09e-01 asym=0.0e+00 lin=dense tol=1e-03; solver did not converge under the com |
| C01 | solver | cuda | fp32 | n=511 | A2 | fd | **NO_CONVERGE** | 1.92e-06 | 3-color central FD tangent; iters=11(ref=7) rms=1.00e-01 asym=7.2e-06 lin=dense tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=511 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp32 | n=511 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp32 | n=511 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp64 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp64 | n=2047 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp64 | n=2047 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp64 | n=2047 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C01 | solver | cuda | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve() uses numpy/scipy CSC + spsolve (CPU FP64 only) |
| C01 | solver | cuda | fp32 | n=2047 | A1-opt | analytic | **NO_CONVERGE** | 5.23e-01 | iters=12(ref=7) rms=5.38e+01 asym=0.0e+00 lin=pcr tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=2047 | A1-frozen | analytic | **NO_CONVERGE** | 5.25e-01 | frozen-tangent Picard contrast (non-quadratic convergence); iters=7(ref=7) rms=5.38e+01 asym=0.0e+00 lin=pcr tol=1e-03; solver did not converge under the common |
| C01 | solver | cuda | fp32 | n=2047 | A2 | fd | **NO_CONVERGE** | 2.34e-01 | 3-color central FD tangent; iters=62(ref=7) rms=5.76e+01 asym=1.1e-05 lin=pcr tol=1e-03; solver did not converge under the common criterion |
| C01 | solver | cuda | fp32 | n=2047 | A3 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C01 | solver | cuda | fp32 | n=2047 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C01 | solver | cuda | fp32 | n=2047 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all element-AD candidates (see compile_failures) |
| C02 | local_op | cuda | fp64 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=32 | A5 | ad | **ERROR** | NA | TorchRuntimeError: RuntimeError when making fake tensor call |
| C02 | local_op | cuda | fp64 | B=32 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=32 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=32 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=32 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=32 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=32 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=256 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=256 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=256 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=256 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=1024 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=1024 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=1024 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=1024 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=4096 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=4096 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=4096 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=4096 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=16384 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=16384 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=16384 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=16384 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=65536 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=65536 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=65536 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=65536 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=65536 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=65536 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=262144 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp64 | B=262144 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp64 | B=262144 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic_element_response requires CPU float64 |
| C02 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=262144 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C02 | local_op | cuda | fp32 | B=262144 | A4-repo-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | local_op | cuda | fp32 | B=262144 | A4-repo-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | local_op_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C02 | local_op_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C02 | assembly | cuda | fp64 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=4(dof=12) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp64 | ne=4(dof=12) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp64 | ne=4(dof=12) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp64 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=4(dof=12) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp64 | ne=4(dof=12) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp64 | ne=4(dof=12) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp32 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=4(dof=12) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp32 | ne=4(dof=12) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp32 | ne=4(dof=12) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp32 | ne=4(dof=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=4(dof=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=4(dof=12) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp32 | ne=4(dof=12) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp32 | ne=4(dof=12) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp64 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=8(dof=24) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp64 | ne=8(dof=24) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp64 | ne=8(dof=24) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp64 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=8(dof=24) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp64 | ne=8(dof=24) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp64 | ne=8(dof=24) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp32 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=8(dof=24) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp32 | ne=8(dof=24) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp32 | ne=8(dof=24) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp32 | ne=8(dof=24) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp64 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=16(dof=48) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp64 | ne=16(dof=48) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp64 | ne=16(dof=48) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp64 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=16(dof=48) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp64 | ne=16(dof=48) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp64 | ne=16(dof=48) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp32 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=16(dof=48) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp32 | ne=16(dof=48) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp32 | ne=16(dof=48) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp32 | ne=16(dof=48) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp64 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=32(dof=96) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp64 | ne=32(dof=96) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp64 | ne=32(dof=96) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp64 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=32(dof=96) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp64 | ne=32(dof=96) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp64 | ne=32(dof=96) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp32 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=32(dof=96) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp32 | ne=32(dof=96) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp32 | ne=32(dof=96) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp32 | ne=32(dof=96) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp64 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp64 | ne=64(dof=192) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp64 | ne=64(dof=192) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp64 | ne=64(dof=192) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp64 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp64 | ne=64(dof=192) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp64 | ne=64(dof=192) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp64 | ne=64(dof=192) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo _assemble requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A1-opt | analytic | **FAIL_ACC** | 9.02e-02 | rel_err=9.025e-02 > tol=1.0e-02 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A2 | fd | **FAIL_ACC** | 4.97e-01 | rel_err=4.972e-01 > tol=1.0e-01 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo _assemble(legacy) requires CPU float64 |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | assembly | cuda | fp32 | ne=64(dof=192) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(analytic) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: beam did not converge in 40 iterations at step 1 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo solve_corotational_beam(legacy) requires CPU float64 |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C02 | solver | cuda | fp32 | ne=64(dof=192) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C03 | local_op | cuda | fp64 | B=32 | A5 | ad | **ERROR** | NA | TorchRuntimeError: RuntimeError when making fake tensor call |
| C03 | local_op_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=32 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=32 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=65536 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=65536 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=262144 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=262144 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | local_op | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C03 | local_op | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C03 | local_op_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C03 | local_op_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=32 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=32 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=256 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=256 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=1024 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=1024 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=4096 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=4096 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=16384 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=16384 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=65536 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=65536 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=262144 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp64 | B=262144 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=32 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=32 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=256 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=256 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=1024 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=1024 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=4096 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=4096 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=16384 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=16384 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=65536 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=65536 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=262144 | A5-rev | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | local_op | cuda | fp32 | B=262144 | A5-fwd | ad | **UNSUPPORTED** | NA | all A5 cofactor candidates failed (see accel_candidates) |
| C03 | assembly | cuda | fp64 | E=24(dof=60) | A3-orig | ad | **FAIL_ACC** | 1.00e+00 | rel_err=1.000e+00 > tol=1.0e-09 |
| C03 | assembly | cuda | fp64 | E=24(dof=60) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | assembly | cuda | fp32 | E=24(dof=60) | A3-orig | ad | **FAIL_ACC** | 1.00e+00 | rel_err=1.000e+00 > tol=1.0e-02 |
| C03 | assembly | cuda | fp32 | E=24(dof=60) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | assembly | cuda | fp64 | E=96(dof=204) | A3-orig | ad | **FAIL_ACC** | 1.00e+00 | rel_err=1.000e+00 > tol=1.0e-09 |
| C03 | assembly | cuda | fp64 | E=96(dof=204) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | assembly | cuda | fp32 | E=96(dof=204) | A3-orig | ad | **FAIL_ACC** | 1.00e+00 | rel_err=1.000e+00 > tol=1.0e-02 |
| C03 | assembly | cuda | fp32 | E=96(dof=204) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | assembly | cuda | fp64 | E=384(dof=780) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | assembly | cuda | fp32 | E=384(dof=780) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | assembly | cuda | fp64 | E=768(dof=1548) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | assembly | cuda | fp32 | E=768(dof=1548) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp64 | E=24(dof=60) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp32 | E=24(dof=60) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp64 | E=96(dof=204) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp32 | E=96(dof=204) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp64 | E=288(dof=588) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp32 | E=288(dof=588) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp64 | E=576(dof=1164) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A1-orig | analytic | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A1-opt | analytic | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C03 | solver | cuda | fp32 | E=576(dof=1164) | A1-opt-c | analytic | **NO_CONVERGE** | NA | NonlinearConvergenceError: failed at load factor 0.975015; minimum increment exhausted |
| C04 | local_op | cuda | fp64 | B=32 | A5 | ad | **ERROR** | NA | TorchRuntimeError: RuntimeError when making fake tensor call |
| C04 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp32 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp64 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.18e-01 | rel_err=1.184e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp32 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp64 | B=1024 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.167e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp64 | B=4096 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.168e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp64 | B=16384 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.168e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp64 | B=65536 | A2 | fd | **FAIL_ACC** | 2.89e-06 | rel_err=2.886e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.169e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp64 | B=262144 | A2 | fd | **FAIL_ACC** | 2.92e-06 | rel_err=2.918e-06 > tol=1.0e-06 |
| C04 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 3.17e-01 | rel_err=3.169e-01 > tol=1.0e-01 |
| C04 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp64 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp64 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp64 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.163e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp32 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp64 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.163e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp32 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | local_op_elastic | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 3.16e-01 | rel_err=3.164e-01 > tol=1.0e-01 |
| C04 | local_op_elastic | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | local_op_elastic | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | local_op_elastic | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | local_op_elastic | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C04 | assembly | cuda | fp64 | n=1(E=1,dof=8) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | assembly | cuda | fp64 | n=1(E=1,dof=8) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | assembly | cuda | fp64 | n=1(E=1,dof=8) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | assembly | cuda | fp64 | n=1(E=1,dof=8) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | solver | cuda | fp64 | n=1(E=1,dof=8) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | solver | cuda | fp64 | n=1(E=1,dof=8) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | solver | cuda | fp64 | n=1(E=1,dof=8) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | solver | cuda | fp64 | n=1(E=1,dof=8) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | assembly | cuda | fp32 | n=1(E=1,dof=8) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | assembly | cuda | fp32 | n=1(E=1,dof=8) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | assembly | cuda | fp32 | n=1(E=1,dof=8) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | assembly | cuda | fp32 | n=1(E=1,dof=8) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | assembly | cuda | fp32 | n=1(E=1,dof=8) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | solver | cuda | fp32 | n=1(E=1,dof=8) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | solver | cuda | fp32 | n=1(E=1,dof=8) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | solver | cuda | fp32 | n=1(E=1,dof=8) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | solver | cuda | fp32 | n=1(E=1,dof=8) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | assembly | cuda | fp64 | n=2(E=4,dof=18) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | assembly | cuda | fp64 | n=2(E=4,dof=18) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | assembly | cuda | fp64 | n=2(E=4,dof=18) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | assembly | cuda | fp64 | n=2(E=4,dof=18) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | solver | cuda | fp64 | n=2(E=4,dof=18) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | solver | cuda | fp64 | n=2(E=4,dof=18) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | solver | cuda | fp64 | n=2(E=4,dof=18) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | solver | cuda | fp64 | n=2(E=4,dof=18) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | assembly | cuda | fp32 | n=2(E=4,dof=18) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | assembly | cuda | fp32 | n=2(E=4,dof=18) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | assembly | cuda | fp32 | n=2(E=4,dof=18) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | assembly | cuda | fp32 | n=2(E=4,dof=18) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | assembly | cuda | fp32 | n=2(E=4,dof=18) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | solver | cuda | fp32 | n=2(E=4,dof=18) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | solver | cuda | fp32 | n=2(E=4,dof=18) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | solver | cuda | fp32 | n=2(E=4,dof=18) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | solver | cuda | fp32 | n=2(E=4,dof=18) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | solver | cuda | fp32 | n=2(E=4,dof=18) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | assembly | cuda | fp64 | n=4(E=16,dof=50) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | assembly | cuda | fp64 | n=4(E=16,dof=50) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | assembly | cuda | fp64 | n=4(E=16,dof=50) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | assembly | cuda | fp64 | n=4(E=16,dof=50) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | solver | cuda | fp64 | n=4(E=16,dof=50) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | solver | cuda | fp64 | n=4(E=16,dof=50) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | solver | cuda | fp64 | n=4(E=16,dof=50) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | solver | cuda | fp64 | n=4(E=16,dof=50) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | assembly | cuda | fp32 | n=4(E=16,dof=50) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | assembly | cuda | fp32 | n=4(E=16,dof=50) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | assembly | cuda | fp32 | n=4(E=16,dof=50) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | assembly | cuda | fp32 | n=4(E=16,dof=50) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | assembly | cuda | fp32 | n=4(E=16,dof=50) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | solver | cuda | fp32 | n=4(E=16,dof=50) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | solver | cuda | fp32 | n=4(E=16,dof=50) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | solver | cuda | fp32 | n=4(E=16,dof=50) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | solver | cuda | fp32 | n=4(E=16,dof=50) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | solver | cuda | fp32 | n=4(E=16,dof=50) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | assembly | cuda | fp64 | n=8(E=64,dof=162) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | assembly | cuda | fp64 | n=8(E=64,dof=162) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | assembly | cuda | fp64 | n=8(E=64,dof=162) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | assembly | cuda | fp64 | n=8(E=64,dof=162) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | solver | cuda | fp64 | n=8(E=64,dof=162) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | solver | cuda | fp64 | n=8(E=64,dof=162) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | solver | cuda | fp64 | n=8(E=64,dof=162) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | solver | cuda | fp64 | n=8(E=64,dof=162) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | assembly | cuda | fp32 | n=8(E=64,dof=162) | A2 | fd | **FAIL_ACC** | 5.47e-01 | rel_err=5.473e-01 > tol=1.0e-01 |
| C04 | assembly | cuda | fp32 | n=8(E=64,dof=162) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | assembly | cuda | fp32 | n=8(E=64,dof=162) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | assembly | cuda | fp32 | n=8(E=64,dof=162) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | assembly | cuda | fp32 | n=8(E=64,dof=162) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C04 | solver | cuda | fp32 | n=8(E=64,dof=162) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: J2 patch did not converge at strain=0.0015 |
| C04 | solver | cuda | fp32 | n=8(E=64,dof=162) | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C04 | solver | cuda | fp32 | n=8(E=64,dof=162) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C04 | solver | cuda | fp32 | n=8(E=64,dof=162) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C04 | solver | cuda | fp32 | n=8(E=64,dof=162) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | local_op | cuda | fp64 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=32 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=32 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 1.43e-01 | rel_err=1.430e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=32 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=32 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=256 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=256 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.33e-01 | rel_err=1.331e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=256 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=256 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=1024 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=1024 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 1.33e-01 | rel_err=1.331e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=1024 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=1024 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=4096 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=4096 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 1.27e-01 | rel_err=1.272e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=4096 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=4096 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=16384 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=16384 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.25e-01 | rel_err=1.251e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=16384 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=16384 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=65536 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=65536 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 1.23e-01 | rel_err=1.231e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=65536 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=65536 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp64 | B=262144 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp64 | B=262144 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 1.15e-01 | rel_err=1.153e-01 > tol=1.0e-01 |
| C05 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | local_op | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C05 | local_op | cuda | fp32 | B=262144 | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | local_op | cuda | fp32 | B=262144 | A4-hess-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | local_op_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C05 | local_op_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C05 | assembly | cuda | fp64 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=8(nf=16) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=8(nf=16) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp64 | ne=8(nf=16) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=8(nf=16) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp64 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=8(nf=16) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp64 | ne=8(nf=16) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp64 | ne=8(nf=16) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp32 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=8(nf=16) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=8(nf=16) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp32 | ne=8(nf=16) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=8(nf=16) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp32 | ne=8(nf=16) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=8(nf=16) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=8(nf=16) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp32 | ne=8(nf=16) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp32 | ne=8(nf=16) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp64 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=16(nf=32) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=16(nf=32) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp64 | ne=16(nf=32) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=16(nf=32) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp64 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=16(nf=32) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp64 | ne=16(nf=32) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp64 | ne=16(nf=32) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp32 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=16(nf=32) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=16(nf=32) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp32 | ne=16(nf=32) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=16(nf=32) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp32 | ne=16(nf=32) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=16(nf=32) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=16(nf=32) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp32 | ne=16(nf=32) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp32 | ne=16(nf=32) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp64 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=32(nf=64) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=32(nf=64) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp64 | ne=32(nf=64) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=32(nf=64) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp64 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=32(nf=64) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp64 | ne=32(nf=64) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp64 | ne=32(nf=64) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp32 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=32(nf=64) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=32(nf=64) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp32 | ne=32(nf=64) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=32(nf=64) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A1-opt | analytic | **FAIL_ACC** | 2.19e-02 | rel_err=2.194e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp32 | ne=32(nf=64) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp64 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=64(nf=128) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=64(nf=128) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp64 | ne=64(nf=128) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=64(nf=128) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp64 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=64(nf=128) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp64 | ne=64(nf=128) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp64 | ne=64(nf=128) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp32 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=64(nf=128) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=64(nf=128) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp32 | ne=64(nf=128) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=64(nf=128) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A1-opt | analytic | **FAIL_ACC** | 1.42e-02 | rel_err=1.419e-02 > tol=1.0e-02 |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp32 | ne=64(nf=128) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp64 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp64 | ne=128(nf=256) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=128(nf=256) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp64 | ne=128(nf=256) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp64 | ne=128(nf=256) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp64 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp64 | ne=128(nf=256) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp64 | ne=128(nf=256) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp64 | ne=128(nf=256) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | assembly | cuda | fp32 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | assembly | cuda | fp32 | ne=128(nf=256) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=128(nf=256) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | assembly | cuda | fp32 | ne=128(nf=256) | A4-hess-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | assembly | cuda | fp32 | ne=128(nf=256) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A1-opt | analytic | **NO_CONVERGE** | NA | RuntimeError: nonpositive tangent at converged equilibrium (lam=-2.035e-03) — did not converge |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: nonpositive tangent at converged equilibrium (lam=-4.267e-03) — did not converge |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 free DOFs and shortening required |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C05 | solver | cuda | fp32 | ne=128(nf=256) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C06 | local_op | cuda | fp64 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 1.07e-01 | rel_err=1.071e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 1.13e-01 | rel_err=1.131e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 1.18e-01 | rel_err=1.181e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 1.14e-01 | rel_err=1.138e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.24e-01 | rel_err=1.238e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 1.17e-01 | rel_err=1.166e-01 > tol=1.0e-01 |
| C06 | local_op | cuda | fp64 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo analytic phase-field assembly requires CPU float64 |
| C06 | local_op | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 1.24e-01 | rel_err=1.240e-01 > tol=1.0e-01 |
| C06 | assembly | cuda | fp64 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp64 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp64 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(analytic) requires CPU float64 |
| C06 | assembly | cuda | fp32 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo phase_field assemble(ad) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=4(E=16,dof=75) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(analytic) requires CPU float64 |
| C06 | solver | cuda | fp32 | n=4(E=16,dof=75) | A2 | fd | **NO_CONVERGE** | NA | RuntimeError: phase-field Newton did not converge at amp=0.0016 |
| C06 | solver | cuda | fp32 | n=4(E=16,dof=75) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo PhaseFieldSolver(ad) requires CPU float64 |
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
| C07 | assembly | cuda | fp64 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=1023 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=1023 | A0 | primal | **FAIL_ACC** | 5.11e-03 | rel_err=5.107e-03 > tol=1.0e-03 |
| C07 | assembly | cuda | fp32 | n=1023 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=4095 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=4095 | A0 | primal | **FAIL_ACC** | 9.01e-02 | rel_err=9.013e-02 > tol=1.0e-03 |
| C07 | assembly | cuda | fp32 | n=4095 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp64 | n=32767 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | assembly | cuda | fp32 | n=32767 | A0 | primal | **FAIL_ACC** | 6.00e+00 | rel_err=5.998e+00 > tol=1.0e-03 |
| C07 | assembly | cuda | fp32 | n=32767 | A1-orig | analytic | **UNSUPPORTED** | NA | repo analytic() + CSC matvec is CPU FP64 only |
| C07 | solver | cuda | fp64 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=31 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=31 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=16 rms=4.23e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=3.16e-01); solver did no |
| C07 | solver | cuda | fp64 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=63 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=63 | A1-opt | analytic | **NO_CONVERGE** | 3.54e-08 | matrix-free analytic JVP Newton-Krylov; iters=7 krylov=40 rms=1.45e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the commo |
| C07 | solver | cuda | fp32 | n=63 | A1-direct | analytic | **NO_CONVERGE** | 3.44e-08 | explicit analytic tridiag direct Newton contrast; iters=6 krylov=0 rms=1.16e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under  |
| C07 | solver | cuda | fp32 | n=63 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=17 rms=4.19e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.63e+00); solver did no |
| C07 | solver | cuda | fp32 | n=63 | A3 | ad | **NO_CONVERGE** | 3.44e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=6 krylov=0 rms=1.16e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cuda | fp32 | n=63 | A4 | ad | **NO_CONVERGE** | 3.54e-08 | matrix-free torch.func.jvp Newton-Krylov; iters=7 krylov=40 rms=1.45e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the com |
| C07 | solver | cuda | fp64 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=127 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=127 | A1-opt | analytic | **NO_CONVERGE** | 4.20e-08 | matrix-free analytic JVP Newton-Krylov; iters=8 krylov=42 rms=5.76e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the commo |
| C07 | solver | cuda | fp32 | n=127 | A1-direct | analytic | **NO_CONVERGE** | 4.20e-08 | explicit analytic tridiag direct Newton contrast; iters=7 krylov=0 rms=5.75e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under  |
| C07 | solver | cuda | fp32 | n=127 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=11 rms=5.80e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=9.58e-02); solver did no |
| C07 | solver | cuda | fp32 | n=127 | A3 | ad | **NO_CONVERGE** | 4.20e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=7 krylov=0 rms=5.75e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cuda | fp32 | n=127 | A4 | ad | **NO_CONVERGE** | 4.20e-08 | matrix-free torch.func.jvp Newton-Krylov; iters=7 krylov=39 rms=5.73e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under the com |
| C07 | solver | cuda | fp32 | n=127 | A5 | ad | **NO_CONVERGE** | 4.20e-08 | A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=7 krylov=39 rms=5.72e-03 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cuda | fp64 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=511 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=511 | A1-opt | analytic | **NO_CONVERGE** | 1.00e+00 | matrix-free analytic JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00); solver did not c |
| C07 | solver | cuda | fp32 | n=511 | A1-direct | analytic | **NO_CONVERGE** | 3.22e-08 | explicit analytic tridiag direct Newton contrast; iters=7 krylov=0 rms=7.40e-02 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under  |
| C07 | solver | cuda | fp32 | n=511 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.52e+00); solver did no |
| C07 | solver | cuda | fp32 | n=511 | A3 | ad | **NO_CONVERGE** | 3.22e-08 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=7 krylov=0 rms=7.40e-02 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conve |
| C07 | solver | cuda | fp32 | n=511 | A4 | ad | **NO_CONVERGE** | 1.00e+00 | matrix-free torch.func.jvp Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00); solver did not |
| C07 | solver | cuda | fp32 | n=511 | A5 | ad | **NO_CONVERGE** | 1.00e+00 | A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=1.05e+00 |
| C07 | solver | cuda | fp64 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp64 | n=2047 | A2 | fd | **NO_CONVERGE** | 4.88e-01 | direction-normalized FD-JVP Newton-Krylov; iters=1 krylov=19 rms=4.16e+01 kb=torch_gpu tol=1e-08 fail=torch gmres did not converge (res=2.26e-03); solver did no |
| C07 | solver | cuda | fp32 | n=2047 | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve('analytic_jvp') uses scipy CSC + splu + gmres (CPU FP64 only) |
| C07 | solver | cuda | fp32 | n=2047 | A1-opt | analytic | **NO_CONVERGE** | 1.00e+00 | matrix-free analytic JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=3.24e+01); solver did not c |
| C07 | solver | cuda | fp32 | n=2047 | A1-direct | analytic | **NO_CONVERGE** | 4.85e-01 | explicit analytic tridiag direct Newton contrast; iters=39 krylov=0 rms=4.16e+01 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not converge under |
| C07 | solver | cuda | fp32 | n=2047 | A2 | fd | **NO_CONVERGE** | 1.00e+00 | direction-normalized FD-JVP Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=5.63e+01); solver did no |
| C07 | solver | cuda | fp32 | n=2047 | A3 | ad | **NO_CONVERGE** | 4.85e-01 | explicit 3-color AD Jacobian direct Newton (repo ad_color); iters=39 krylov=0 rms=4.16e+01 kb=torch_gpu tol=1e-03 fail=line search rejected; solver did not conv |
| C07 | solver | cuda | fp32 | n=2047 | A4 | ad | **NO_CONVERGE** | 1.00e+00 | matrix-free torch.func.jvp Newton-Krylov; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=3.24e+01); solver did not |
| C07 | solver | cuda | fp32 | n=2047 | A5 | ad | **NO_CONVERGE** | 1.00e+00 | A5=compile(jvp(res_unit)) + pure-GPU GMRES+PCR/LU precond; iters=0 krylov=11 rms=5.78e+01 kb=torch_gpu tol=1e-03 fail=torch gmres did not converge (res=3.24e+01 |
| C08 | local_jvp | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 1.64e-01 | rel_err=1.640e-01 > tol=1.0e-01 |
| C08 | local_jvp | cuda | fp64 | B=262144 | A2 | fd | **FAIL_ACC** | 2.30e-03 | rel_err=2.305e-03 > tol=1.0e-06 |
| C08 | assembly | cuda | fp64 | N=48(dof=144) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=48(dof=144) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=48(dof=144) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=48(dof=144) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=384(dof=1152) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=384(dof=1152) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=384(dof=1152) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=384(dof=1152) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=3072(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=3072(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=3072(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=3072(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | matfree_action | cuda | fp32 | N=3072(dof=9216) | A2 | fd | **FAIL_ACC** | 1.43e-01 | rel_err=1.434e-01 > tol=1.0e-01 |
| C08 | assembly | cuda | fp64 | N=12288(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp64 | N=12288(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=12288(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | assembly | cuda | fp32 | N=12288(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | repo BurgersImplicitOperator.jacobian requires CPU FP64 + scipy CSR |
| C08 | matfree_action | cuda | fp32 | N=12288(dof=36864) | A2 | fd | **FAIL_ACC** | 1.03e-01 | rel_err=1.032e-01 > tol=1.0e-01 |
| C08 | solver_direct | cuda | fp64 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp64 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp64 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp64 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp32 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp32 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp32 | N=16(dof=48,steps=26) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp32 | N=16(dof=48,steps=26) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp64 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp64 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp64 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp64 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp32 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp32 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp32 | N=32(dof=96,steps=72) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp32 | N=32(dof=96,steps=72) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp64 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp64 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp64 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp64 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_direct | cuda | fp32 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_direct | cuda | fp32 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit direct requires CPU FP64 + scipy spsolve |
| C08 | solver_matfree | cuda | fp32 | N=64(dof=192,steps=205) | A1-orig | analytic | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C08 | solver_matfree | cuda | fp32 | N=64(dof=192,steps=205) | A4-orig | ad | **UNSUPPORTED** | NA | repo solve_burgers_implicit matrixfree requires CPU FP64 + scipy gmres |
| C09 | field_jvp | cuda | fp64 | N=4(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=4(dof=192) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=4(dof=192) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=4(dof=192) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=8(dof=1536) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=8(dof=1536) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=8(dof=1536) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=8(dof=1536) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=12(dof=5184) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=12(dof=5184) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=12(dof=5184) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=12(dof=5184) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=16(dof=12288) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=16(dof=12288) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=16(dof=12288) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=16(dof=12288) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=24(dof=41472) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp64 | N=24(dof=41472) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=24(dof=41472) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | field_jvp | cuda | fp32 | N=24(dof=41472) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 face velocity required |
| C09 | solver | cuda | fp64 | N=4(dof=192,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=4(dof=192,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=4(dof=192,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=4(dof=192,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=8(dof=1536,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=8(dof=1536,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=8(dof=1536,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=8(dof=1536,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=12(dof=5184,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=12(dof=5184,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=12(dof=5184,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=12(dof=5184,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=16(dof=12288,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp64 | N=16(dof=12288,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=16(dof=12288,steps=3) | A1-orig | analytic | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C09 | solver | cuda | fp32 | N=16(dof=12288,steps=3) | A4-orig | ad | **UNSUPPORTED** | NA | repo NewtonMACSolver.step_newton requires CPU FP64 + scipy gmres |
| C10 | local_op_phys_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C10 | local_op_phys | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | local_op_phys | cuda | fp32 | B=32 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C10 | local_op_phys | cuda | fp32 | B=32 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C10 | local_op_phys | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | local_op_phys | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C10 | local_op_phys_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C10 | local_op_phys | cuda | fp64 | B=256 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp32 | B=256 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp64 | B=1024 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp32 | B=1024 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp64 | B=4096 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp32 | B=4096 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp64 | B=16384 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp32 | B=16384 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp64 | B=65536 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp32 | B=65536 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp64 | B=262144 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_phys | cuda | fp32 | B=262144 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp64 | B=32 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp32 | B=32 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp64 | B=256 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp32 | B=256 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp64 | B=1024 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp32 | B=1024 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp64 | B=4096 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp32 | B=4096 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp64 | B=16384 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp32 | B=16384 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp64 | B=65536 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp32 | B=65536 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp64 | B=262144 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | local_op_hllc | cuda | fp32 | B=262144 | REF | analytic | **ERROR** | NA | element 0 of tensors does not require grad and does not have a grad_fn |
| C10 | dg_jvp | cuda | fp64 | N=24(dof=216) | A4-orig | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp64 | N=24(dof=216) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp64 | N=24(dof=216) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for dg_jvp A5 (see compile_failures) |
| C10 | dg_jvp | cuda | fp32 | N=24(dof=216) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=24(dof=216) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=24(dof=216) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp32 | N=24(dof=216) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for dg_jvp A5 (see compile_failures) |
| C10 | dg_jvp | cuda | fp64 | N=192(dof=1728) | A4-orig | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp64 | N=192(dof=1728) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp64 | N=192(dof=1728) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for dg_jvp A5 (see compile_failures) |
| C10 | dg_jvp | cuda | fp32 | N=192(dof=1728) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=192(dof=1728) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=192(dof=1728) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp32 | N=192(dof=1728) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for dg_jvp A5 (see compile_failures) |
| C10 | dg_jvp | cuda | fp64 | N=1536(dof=13824) | A4-orig | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp64 | N=1536(dof=13824) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp64 | N=1536(dof=13824) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for dg_jvp A5 (see compile_failures) |
| C10 | dg_jvp | cuda | fp32 | N=1536(dof=13824) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=1536(dof=13824) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=1536(dof=13824) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp32 | N=1536(dof=13824) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for dg_jvp A5 (see compile_failures) |
| C10 | dg_jvp | cuda | fp64 | N=8192(dof=73728) | A4-orig | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp64 | N=8192(dof=73728) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp64 | N=8192(dof=73728) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for dg_jvp A5 (see compile_failures) |
| C10 | dg_jvp | cuda | fp32 | N=8192(dof=73728) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=8192(dof=73728) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 conservative states required |
| C10 | dg_jvp | cuda | fp32 | N=8192(dof=73728) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | dg_jvp | cuda | fp32 | N=8192(dof=73728) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for dg_jvp A5 (see compile_failures) |
| C10 | rollout | cuda | fp64 | N=16(dof=144) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | rollout | cuda | fp64 | N=16(dof=144) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C10 | rollout | cuda | fp32 | N=16(dof=144) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | rollout | cuda | fp32 | N=16(dof=144) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C10 | rollout | cuda | fp64 | N=32(dof=288) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | rollout | cuda | fp64 | N=32(dof=288) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C10 | rollout | cuda | fp32 | N=32(dof=288) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | rollout | cuda | fp32 | N=32(dof=288) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C10 | rollout | cuda | fp64 | N=64(dof=576) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | rollout | cuda | fp64 | N=64(dof=576) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C10 | rollout | cuda | fp32 | N=64(dof=576) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | rollout | cuda | fp32 | N=64(dof=576) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C10 | rollout | cuda | fp64 | N=128(dof=1152) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | rollout | cuda | fp64 | N=128(dof=1152) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C10 | rollout | cuda | fp32 | N=128(dof=1152) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C10 | rollout | cuda | fp32 | N=128(dof=1152) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C11 | local_jet | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=32 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=256 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=1024 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=4096 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=16384 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=65536 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | local_jet | cuda | fp32 | B=262144 | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite FP64 spatial jets required |
| C11 | solver | cuda | fp64 | P2_N=12(dof=36,steps=17) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=12(dof=36,steps=17) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=12(dof=36,steps=17) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=12(dof=36,steps=17) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=24(dof=72,steps=34) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=24(dof=72,steps=34) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=24(dof=72,steps=34) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=24(dof=72,steps=34) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=48(dof=144,steps=67) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P2_N=48(dof=144,steps=67) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=48(dof=144,steps=67) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P2_N=48(dof=144,steps=67) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=12(dof=48,steps=24) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=12(dof=48,steps=24) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=12(dof=48,steps=24) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=12(dof=48,steps=24) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=24(dof=96,steps=47) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=24(dof=96,steps=47) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=24(dof=96,steps=47) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=24(dof=96,steps=47) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=48(dof=192,steps=94) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=48(dof=192,steps=94) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=48(dof=192,steps=94) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=48(dof=192,steps=94) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=192(dof=768,steps=374) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp64 | P3_N=192(dof=768,steps=374) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=192(dof=768,steps=374) | A1-orig | analytic | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C11 | solver | cuda | fp32 | P3_N=192(dof=768,steps=374) | A4-orig | ad | **UNSUPPORTED** | NA | repo AderBurgers.step enforces CPU FP64 only ('invalid modal state or time step') |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp32 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp64 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp32 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_bgk | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_bgk | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_bgk_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp64 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp64 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp32 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp64 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp32 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | local_op_mrt | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | local_op_mrt | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C12 | local_op_mrt_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C12 | spectral_scan | cuda | fp64 | K=17x17(pts=3468) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp64 | K=17x17(pts=3468) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp64 | K=17x17(pts=3468) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | spectral_scan | cuda | fp64 | K=17x17(pts=3468) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for spectral_scan A5 (see compile_failures) |
| C12 | spectral_scan | cuda | fp32 | K=17x17(pts=3468) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp32 | K=17x17(pts=3468) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp32 | K=17x17(pts=3468) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | spectral_scan | cuda | fp32 | K=17x17(pts=3468) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for spectral_scan A5 (see compile_failures) |
| C12 | spectral_scan | cuda | fp64 | K=33x33(pts=13068) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp64 | K=33x33(pts=13068) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp64 | K=33x33(pts=13068) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | spectral_scan | cuda | fp64 | K=33x33(pts=13068) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for spectral_scan A5 (see compile_failures) |
| C12 | spectral_scan | cuda | fp32 | K=33x33(pts=13068) | A1-orig | analytic | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp32 | K=33x33(pts=13068) | A4-orig | ad | **UNSUPPORTED** | NA | repo von_neumann.lambda_max_grid is NumPy CPU FP64-only |
| C12 | spectral_scan | cuda | fp32 | K=33x33(pts=13068) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | spectral_scan | cuda | fp32 | K=33x33(pts=13068) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for spectral_scan A5 (see compile_failures) |
| C12 | rollout | cuda | fp64 | N=16(dof=2304) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | rollout | cuda | fp64 | N=16(dof=2304) | A4-Jrev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | rollout | cuda | fp64 | N=16(dof=2304) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C12 | rollout | cuda | fp32 | N=16(dof=2304) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | rollout | cuda | fp32 | N=16(dof=2304) | A4-Jrev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | rollout | cuda | fp32 | N=16(dof=2304) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C12 | rollout | cuda | fp64 | N=32(dof=9216) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | rollout | cuda | fp64 | N=32(dof=9216) | A4-Jrev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | rollout | cuda | fp64 | N=32(dof=9216) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C12 | rollout | cuda | fp32 | N=32(dof=9216) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | rollout | cuda | fp32 | N=32(dof=9216) | A4-Jrev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | rollout | cuda | fp32 | N=32(dof=9216) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C12 | rollout | cuda | fp64 | N=64(dof=36864) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | rollout | cuda | fp64 | N=64(dof=36864) | A4-Jrev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | rollout | cuda | fp64 | N=64(dof=36864) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C12 | rollout | cuda | fp32 | N=64(dof=36864) | A4 | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C12 | rollout | cuda | fp32 | N=64(dof=36864) | A4-Jrev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C12 | rollout | cuda | fp32 | N=64(dof=36864) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for rollout A5 (see compile_failures) |
| C13 | field_jvp | cuda | fp64 | N=16(cuts=70) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=16(cuts=70) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=16(cuts=70) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=16(cuts=70) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=16(dof=2304) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=16(dof=2304) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=16(dof=2304) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=16(dof=2304) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=32(cuts=138) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=32(cuts=138) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=32(cuts=138) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=32(cuts=138) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=32(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=32(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=32(dof=9216) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=32(dof=9216) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=64(cuts=276) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=64(cuts=276) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=64(cuts=276) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=64(cuts=276) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=64(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=64(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=64(dof=36864) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=64(dof=36864) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=128(cuts=548) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp64 | N=128(cuts=548) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=128(cuts=548) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | field_jvp | cuda | fp32 | N=128(cuts=548) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=128(dof=147456) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp64 | N=128(dof=147456) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=128(dof=147456) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C13 | rollout | cuda | fp32 | N=128(dof=147456) | A4-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 fields required |
| C14 | local_op_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=32 | A2 | fd | **FAIL_ACC** | 3.92e-01 | rel_err=3.924e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=32 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=256 | A2 | fd | **FAIL_ACC** | 5.05e-01 | rel_err=5.053e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=256 | A3 | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=1024 | A2 | fd | **FAIL_ACC** | 4.67e-01 | rel_err=4.669e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=4096 | A2 | fd | **FAIL_ACC** | 4.55e-01 | rel_err=4.552e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=16384 | A2 | fd | **FAIL_ACC** | 4.59e-01 | rel_err=4.589e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=65536 | A2 | fd | **FAIL_ACC** | 4.56e-01 | rel_err=4.564e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=65536 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=262144 | A2 | fd | **FAIL_ACC** | 4.58e-01 | rel_err=4.583e-01 > tol=1.0e-01 |
| C14 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | local_op | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=262144 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | local_op | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | local_op | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C14 | local_op_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C14 | local_op_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C14 | step | cuda | fp64 | B=32 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp64 | B=32 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=32 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp64 | B=256 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=256 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp64 | B=1024 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=1024 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp64 | B=4096 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=4096 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp64 | B=16384 | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | step | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | step | cuda | fp32 | B=16384 | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | step | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | step | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 step candidates |
| C14 | solver | cuda | fp64 | div=20(steps=24) | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp64 | div=20(steps=24) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp64 | div=20(steps=24) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | solver | cuda | fp32 | div=20(steps=24) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=20(steps=24) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=20(steps=24) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp32 | div=20(steps=24) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | solver | cuda | fp64 | div=40(steps=48) | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp64 | div=40(steps=48) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp64 | div=40(steps=48) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | solver | cuda | fp32 | div=40(steps=48) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=40(steps=48) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=40(steps=48) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp32 | div=40(steps=48) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | solver | cuda | fp64 | div=80(steps=96) | A3-orig | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp64 | div=80(steps=96) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp64 | div=80(steps=96) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A1-opt | analytic | **FAIL_ACC** | 2.00e-02 | rel_err=2.002e-02 > tol=1.0e-02; FP32 Newton tol=1e-6 (fp64=1e-12) |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: nonempty FP64 separation with shape (...,3) required |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A4-rev | ad | **ERROR** | NA | RuntimeError: Cannot access data pointer of Tensor that doesn't have storage |
| C14 | solver | cuda | fp32 | div=80(steps=96) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp64 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=32 | A5 | ad | **ERROR** | NA | TorchRuntimeError: RuntimeError when making fake tensor call |
| C15 | local_op_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp32 | B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=32 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=32 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp64 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=65536 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp32 | B=65536 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=65536 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp64 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=262144 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | local_op | cuda | fp32 | B=262144 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | local_op | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=262144 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | local_op | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | local_op | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | local_op_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C15 | local_op_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp64 | B=64 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=64 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=64 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=64 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=64 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp64 | B=64 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp32 | B=64 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=64 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=64 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=64 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=64 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp32 | B=64 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp64 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp32 | B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp64 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp32 | B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp64 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp32 | B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp64 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C15 | solver | cuda | fp32 | B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: positive CPU FP64 batch [stiffness, failure strain, speed] required |
| C15 | solver | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C15 | solver | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C15 | solver | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C16 | local_jvp | cuda | fp64 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp64 | n8_B=2048 | A4-Jrev | ad | **OOM** | NA | CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 5.55 GiB is free. Including non-PyTorch memory, this process ha |
| C16 | local_jvp | cuda | fp32 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | local_jvp | cuda | fp32 | n8_B=2048 | A4-Jrev | ad | **OOM** | NA | CUDA out of memory. Tried to allocate 7.62 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.43 GiB is free. Including non-PyTorch memory, this process ha |
| C16 | solver | cuda | fp64 | n=6(N=34,cloud=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=6(N=34,cloud=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=6(N=34,cloud=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=6(N=34,cloud=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=8(N=61,cloud=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=8(N=61,cloud=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=8(N=61,cloud=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=8(N=61,cloud=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=12(N=139,cloud=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=12(N=139,cloud=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=12(N=139,cloud=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=12(N=139,cloud=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=16(N=249,cloud=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp64 | n=16(N=249,cloud=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=16(N=249,cloud=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C16 | solver | cuda | fp32 | n=16(N=249,cloud=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 coupled positions required |
| C17 | local_jvp | cuda | fp64 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=8 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=128 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=512 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp64 | n8_B=2048 | A4-Jrev | ad | **OOM** | NA | CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capacity of 39.49 GiB of which 5.48 GiB is free. Including non-PyTorch memory, this process ha |
| C17 | local_jvp | cuda | fp32 | n8_B=2048 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | local_jvp | cuda | fp32 | n8_B=2048 | A4-Jrev | ad | **OOM** | NA | CUDA out of memory. Tried to allocate 8.00 GiB. GPU 0 has a total capacity of 39.49 GiB of which 6.39 GiB is free. Including non-PyTorch memory, this process ha |
| C17 | solver | cuda | fp64 | n=6(N=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=6(N=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=6(N=36) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=6(N=36) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=8(N=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=8(N=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=8(N=64) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=8(N=64) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=12(N=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=12(N=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=12(N=144) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=12(N=144) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=16(N=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp64 | n=16(N=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=16(N=256) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C17 | solver | cuda | fp32 | n=16(N=256) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: finite CPU FP64 positions (N,2) required |
| C18 | local_jvp | cuda | fp32 | s0_B=4 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=16 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=64 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | local_jvp | cuda | fp32 | s0_B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=0(P=20,V=12) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=0(P=20,V=12) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=1(P=80,V=42) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=1(P=80,V=42) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=2(P=320,V=162) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C18 | solver | cuda | fp32 | s=2(P=320,V=162) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo added_mass_directional hardcodes FP64 only |
| C19 | local_op | cuda | fp64 | B=32 | A5 | ad | **ERROR** | NA | TorchRuntimeError: RuntimeError when making fake tensor call |
| C19 | local_op_scalar | cuda | fp64 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp64 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp32 | B=32 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=32 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=32 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp32 | B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp32 | B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp32 | B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp64 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp64 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp64 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp64 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp32 | B=256 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp32 | B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp32 | B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp32 | B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp64 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp64 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp64 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp64 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp32 | B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp32 | B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp32 | B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp32 | B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp64 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp64 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp64 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp64 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp32 | B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp32 | B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp32 | B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp32 | B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp64 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp64 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp64 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp64 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp32 | B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp32 | B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp32 | B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp32 | B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp64 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=65536 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp64 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp64 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp64 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp32 | B=65536 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=65536 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=65536 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=65536 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp32 | B=65536 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp32 | B=65536 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp32 | B=65536 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp64 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=262144 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp64 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp64 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp64 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp64 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | local_op | cuda | fp32 | B=262144 | A3-orig | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=262144 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=262144 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | local_op | cuda | fp32 | B=262144 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | local_op | cuda | fp32 | B=262144 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C19 | local_op_scalar | cuda | fp32 | B=262144 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C19 | local_op_scalar | cuda | fp32 | B=262144 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C19 | assembly | cuda | fp64 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=16(dof=34) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp64 | nc=16(dof=34) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp64 | nc=16(dof=34) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp64 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=16(dof=34) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp64 | nc=16(dof=34) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp64 | nc=16(dof=34) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp32 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=16(dof=34) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp32 | nc=16(dof=34) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp32 | nc=16(dof=34) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp32 | nc=16(dof=34) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=16(dof=34) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=16(dof=34) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp32 | nc=16(dof=34) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp32 | nc=16(dof=34) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp64 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=32(dof=66) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp64 | nc=32(dof=66) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp64 | nc=32(dof=66) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp64 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=32(dof=66) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp64 | nc=32(dof=66) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp64 | nc=32(dof=66) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp32 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=32(dof=66) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp32 | nc=32(dof=66) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp32 | nc=32(dof=66) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp32 | nc=32(dof=66) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=32(dof=66) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=32(dof=66) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp32 | nc=32(dof=66) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp32 | nc=32(dof=66) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp64 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=64(dof=130) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp64 | nc=64(dof=130) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp64 | nc=64(dof=130) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp64 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=64(dof=130) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp64 | nc=64(dof=130) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp64 | nc=64(dof=130) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp32 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=64(dof=130) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp32 | nc=64(dof=130) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp32 | nc=64(dof=130) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp32 | nc=64(dof=130) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=64(dof=130) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=64(dof=130) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp32 | nc=64(dof=130) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp32 | nc=64(dof=130) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp64 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=128(dof=258) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp64 | nc=128(dof=258) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp64 | nc=128(dof=258) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp64 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=128(dof=258) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp64 | nc=128(dof=258) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp64 | nc=128(dof=258) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp32 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=128(dof=258) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp32 | nc=128(dof=258) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp32 | nc=128(dof=258) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp32 | nc=128(dof=258) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=128(dof=258) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=128(dof=258) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp32 | nc=128(dof=258) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp32 | nc=128(dof=258) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp64 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp64 | nc=256(dof=514) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp64 | nc=256(dof=514) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp64 | nc=256(dof=514) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp64 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp64 | nc=256(dof=514) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp64 | nc=256(dof=514) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp64 | nc=256(dof=514) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | assembly | cuda | fp32 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(analytic) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.jacobian(ad) requires CPU float64 |
| C19 | assembly | cuda | fp32 | nc=256(dof=514) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | assembly | cuda | fp32 | nc=256(dof=514) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | assembly | cuda | fp32 | nc=256(dof=514) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C19 | solver | cuda | fp32 | nc=256(dof=514) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(analytic) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=256(dof=514) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo ThermoelasticLine.step(ad) requires CPU float64 |
| C19 | solver | cuda | fp32 | nc=256(dof=514) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C19 | solver | cuda | fp32 | nc=256(dof=514) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C19 | solver | cuda | fp32 | nc=256(dof=514) | A5 | ad | **UNSUPPORTED** | NA | torch.compile failed for all A5 candidates (see compile_failures) |
| C20 | local_op | cuda | fp64 | n16_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op_scalar | cuda | fp64 | n16_B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp64 | n16_B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=32 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=32 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=32 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=32 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=32 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=32 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp32 | n16_B=32 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp32 | n16_B=32 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp32 | n16_B=32 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=256 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp64 | n16_B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp64 | n16_B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp64 | n16_B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=256 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=256 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=256 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=256 | A3 | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=256 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=256 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp32 | n16_B=256 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp32 | n16_B=256 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp32 | n16_B=256 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp64 | n16_B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp64 | n16_B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp64 | n16_B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp32 | n16_B=1024 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp32 | n16_B=1024 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp32 | n16_B=1024 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp64 | n16_B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp64 | n16_B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp64 | n16_B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp32 | n16_B=4096 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp32 | n16_B=4096 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp32 | n16_B=4096 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp64 | n16_B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp64 | n16_B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp64 | n16_B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp32 | n16_B=16384 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp32 | n16_B=16384 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp32 | n16_B=16384 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp64 | n16_B=32768 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp64 | n16_B=32768 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp64 | n16_B=32768 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A1-opt-c | analytic | **UNSUPPORTED** | NA | all A1-opt-c accelerator candidates failed (see accel_candidates) |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.jacobian is CPU FP64 only |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A3 | ad | **ERROR** | NA | subset k=32 failed: NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | local_op | cuda | fp32 | n16_B=32768 | A5 | ad | **UNSUPPORTED** | NA | all A5 accelerator candidates failed (see accel_candidates) |
| C20 | local_op_scalar | cuda | fp32 | n16_B=32768 | A4g-rev | ad | **ERROR** | NA | RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn |
| C20 | local_op_scalar | cuda | fp32 | n16_B=32768 | A5g-rev | ad | **UNSUPPORTED** | NA | all A5g-rev accelerator candidates failed (see accel_candidates) |
| C20 | solver | cuda | fp64 | n=4(2n=8,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=4(2n=8,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=4(2n=8,b=2.0) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | solver | cuda | fp64 | n=4(2n=8,b=2.0) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | solver | cuda | fp64 | n=4(2n=8,b=2.0) | A5 | ad | **UNSUPPORTED** | NA | torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures) |
| C20 | solver | cuda | fp32 | n=4(2n=8,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=4(2n=8,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=4(2n=8,b=2.0) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | solver | cuda | fp32 | n=4(2n=8,b=2.0) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | solver | cuda | fp32 | n=4(2n=8,b=2.0) | A5 | ad | **UNSUPPORTED** | NA | torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures) |
| C20 | solver | cuda | fp64 | n=16(2n=32,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=16(2n=32,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=16(2n=32,b=2.0) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | solver | cuda | fp64 | n=16(2n=32,b=2.0) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | solver | cuda | fp64 | n=16(2n=32,b=2.0) | A5 | ad | **UNSUPPORTED** | NA | torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures) |
| C20 | solver | cuda | fp32 | n=16(2n=32,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=16(2n=32,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=16(2n=32,b=2.0) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | solver | cuda | fp32 | n=16(2n=32,b=2.0) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | solver | cuda | fp32 | n=16(2n=32,b=2.0) | A5 | ad | **UNSUPPORTED** | NA | torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures) |
| C20 | solver | cuda | fp64 | n=64(2n=128,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=64(2n=128,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=64(2n=128,b=2.0) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | solver | cuda | fp64 | n=64(2n=128,b=2.0) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | solver | cuda | fp64 | n=64(2n=128,b=2.0) | A5 | ad | **UNSUPPORTED** | NA | torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures) |
| C20 | solver | cuda | fp32 | n=64(2n=128,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=64(2n=128,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=64(2n=128,b=2.0) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | solver | cuda | fp32 | n=64(2n=128,b=2.0) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | solver | cuda | fp32 | n=64(2n=128,b=2.0) | A5 | ad | **UNSUPPORTED** | NA | torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures) |
| C20 | solver | cuda | fp64 | n=128(2n=256,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=128(2n=256,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp64 | n=128(2n=256,b=2.0) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | solver | cuda | fp64 | n=128(2n=256,b=2.0) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | solver | cuda | fp64 | n=128(2n=256,b=2.0) | A5 | ad | **UNSUPPORTED** | NA | torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures) |
| C20 | solver | cuda | fp32 | n=128(2n=256,b=2.0) | A1-orig | analytic | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=128(2n=256,b=2.0) | A3-orig | ad | **UNSUPPORTED** | NA | ValueError: repo AddedMassSystem.step is CPU FP64 only |
| C20 | solver | cuda | fp32 | n=128(2n=256,b=2.0) | A4-rev | ad | **UNSUPPORTED** | NA | NotImplementedError: Cannot access storage of TensorWrapper |
| C20 | solver | cuda | fp32 | n=128(2n=256,b=2.0) | A4-fwd | ad | **ERROR** | NA | RuntimeError: InferenceMode::is_enabled() && primal.is_inference() && tangent.is_inference() INTERNAL ASSERT FAILED at "/pytorch/aten/src/ATen/native/AutogradCo |
| C20 | solver | cuda | fp32 | n=128(2n=256,b=2.0) | A5 | ad | **UNSUPPORTED** | NA | torch.compile(jacrev/jacfwd) failed for monolithic solver (see compile_failures) |
