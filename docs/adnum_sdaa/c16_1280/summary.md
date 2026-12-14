# C16 SPH FSI Gate Linearization: SDAA Test Result

- Issue: `cxs503/TensorSPH#1280` (总任务 `cxs503/TensorPlatform#1405`)
- Mission: `m32109` · 锚点 `adnum-sdaa-e1-c16-c17-r2`
- Headline: **HONEST-FAIL** — C16 所有本地算子（force/energy/action）在真实 SDAA 上均因原代码 CPU 约束无法运行

## 1. 案例介绍

C16 模块（`src/tensorsph/fsi_gate_linearization.py`）对 SPH 流体-弹性门耦合系统提供三种局部 Jacobian 后端：`analytic`（解析式）、`finite_difference`（中心差分）、`ad`（`torch.func.jvp` 前向模式 AD）。

原 PR #1280 的验收证据全部来自 CPU（PyTorch 2.7.1+cpu）；本单在 `lbm_test:snap_1114` 镜像（torch 2.7.1 / torch_sdaa 3.1.1a3+gite3971b9 / SDAA Driver+Runtime 3.1.0）内尝试复验。

## 2. 测试过程

1. **只读检出**：`git -C /root/tensor-ecosystem/TensorSPH archive 4b926dbb985fcd73c673cbd8a9ec5488039e89ee` 打包，传至 99 宿主机 `/tmp/c16_sdaa_run/src_repo`。
2. **SDAA 通道**：通过 `run_remote.py` 经已批准通道起隔离容器 `docker run --device /dev/tcaicard0 lbm_test:snap_1114`。
3. **测试范围**：Lattice sizes n=6,7,8,10,12,16（总粒子数 36-256），覆盖 `force`/`energy`/`action` 三种方法，三种后端 `analytic`/`fd`/`ad`。

## 3. 计算结果

### 3.1 数值测试

| 方法 | 后端 | SDAA 状态 | 原因 |
|---|---|---|---|
| force | analytic | FAIL | `_check` 要求 CPU FP64 位置 |
| force | fd | FAIL | `_check` 要求 CPU FP64 位置 |
| force | ad | FAIL | `_check` 要求 CPU FP64 位置 + jvp 不可用 |
| energy | analytic | FAIL | `_check` 要求 CPU FP64 位置 |
| energy | fd | FAIL | `_check` 要求 CPU FP64 位置 |
| energy | ad | FAIL | `_check` 要求 CPU FP64 位置 + jvp 不可用 |
| action | analytic | FAIL | `_check` 要求 CPU FP64 位置 |
| action | fd | FAIL | `_check` 要求 CPU FP64 位置 |
| action | ad | FAIL | `_check` 要求 CPU FP64 位置 + jvp 不可用 |

### 3.2 求解器测试（CPU 对照）

| n | 后端 | CPU 状态 | corrections | krylov |
|---|---|---|---|---|
| 6 | analytic | RUN | 1 | 2 |
| 6 | fd | RUN | 1 | 2 |
| 6 | ad | FAIL | - | - |
| 8 | analytic | RUN | 1 | 2 |
| 8 | fd | RUN | 1 | 2 |
| 8 | ad | FAIL | - | - |
| 12 | analytic | RUN | 1 | 2 |
| 12 | fd | RUN | 1 | 2 |
| 12 | ad | FAIL | - | - |

**注意**：`ad` 后端在 CPU 上也失败，因为 `torch.func.jvp`（前向模式 AD）在 SDAA 后端不可用（`AttributeError: 'function' object has no attribute 'graph'`），此限制同样影响 CPU 路径。

## 4. 根因分析

C16 原代码中 `CoupledGate._check()` 方法硬编码要求 `q.device.type != 'cpu'`（即必须为 CPU）：

```python
def _check(self, q):
    if (q.shape != (len(self.mass), 2) or q.dtype != torch.float64
            or q.device.type != 'cpu' or not bool(torch.isfinite(q).all())):
        raise ValueError('finite CPU FP64 coupled positions required')
```

此约束适用于 `force()`、`energy()`、`action()`、`step()` 所有方法。因此 C16 的所有本地算子都无法在 SDAA 上运行。

此外，`ad` 后端依赖 `torch.func.jvp`（前向模式 AD），而 SDAA 后端不支持前向模式 AD（与 C12 算子矩阵结论一致：`jacfwd`/`jvp`/`hessian` 均报 `'function' object has no attribute 'graph'`）。

## 5. 结论

- **数值裁决**: NOT_RUN（所有 SDAA 算子因 CPU 约束失败）
- **性能裁决**: NOT_RUN（无 SDAA 计时数据）
- **资源裁决**: NOT_RUN（无 SDAA 运行）
- **阻塞项**: C16 原代码的 `CoupledGate._check()` 硬编码 CPU 约束，需修改源码才能上 SDAA

## 6. 修复建议

若要在 SDAA 上测试 C16，需要修改 `fsi_gate_linearization.py` 中的 `_check` 方法，移除 `q.device.type != 'cpu'` 约束，并改用 `q.device.type in ('cpu', 'sdaa')` 或类似条件。

## TEST_RESULT

```
TEST_RESULT
  issue: cxs503/TensorSPH#1280
  parent_issue: cxs503/TensorPlatform#1405
  mission_id: m32109
  anchor: adnum-sdaa-e1-c16-c17-r2
  tested_sha: 4b926dbb985fcd73c673cbd8a9ec5488039e89ee
  source_repo: TensorSPH (PR #1280 merged)
  adapter_script: docs/adnum_sdaa/c16_1280/run_c16_sdaa.py
  host_orchestration: docs/adnum_sdaa/c16_1280/run_remote.py
  device: /dev/tcaicard0 (TECO_AICARD, 64GB, SDAA Driver 3.1.0 / Runtime 3.1.0)
  runtime: torch 2.7.1, torch_sdaa 3.1.1a3+gite3971b9, numpy 2.4.6, python 3.11.6, image lbm_test:snap_1114
  sdaa_run:
    card: 0
    exit_code: 0
    elapsed_sec: 11.6
  verdict_numeric: NOT_RUN (all SDAA arms blocked by CPU-only _check constraint)
  verdict_performance: NOT_RUN (no SDAA timing data)
  verdict_resource: NOT_RUN (no SDAA execution)
  negative_results: 
    - CoupledGate._check() requires CPU FP64 positions (hardcoded in original code)
    - torch.func.jvp (forward AD) not supported on SDAA backend (graph attribute error)
  blocked_items: 
    - All CoupledGate methods (force/energy/action/step) blocked by CPU constraint
    - ad backend blocked by forward AD unavailability
  scope_note: C16 is a local_operator (FSI gate Jacobian); NOT a full FSI solver
  reproduce:
    - git -C /root/tensor-ecosystem/TensorSPH archive 4b926dbb985fcd73c673cbd8a9ec5488039e89ee | tar xzf - -C /tmp/c16_sdaa_run/src_repo
    - python3 docs/adnum_sdaa/c16_1280/run_remote.py lock
    - python3 docs/adnum_sdaa/c16_1280/run_remote.py stage <card>
    - python3 docs/adnum_sdaa/c16_1280/run_remote.py launch <card>
    - python3 docs/adnum_sdaa/c16_1280/run_remote.py poll <card>
    - python3 docs/adnum_sdaa/c16_1280/run_remote.py fetch <card>
    - python3 docs/adnum_sdaa/c16_1280/run_remote.py cleanup <card>
  artifacts: docs/adnum_sdaa/c16_1280/ (results.json, docker.log, device_info.txt)
```
