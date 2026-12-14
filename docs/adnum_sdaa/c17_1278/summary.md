# C17 Periodic WCSPH Pressure Implicit: SDAA Test Result

- Issue: `cxs503/TensorSPH#1278` (总任务 `cxs503/TensorPlatform#1405`)
- Mission: `m32109` · 锚点 `adnum-sdaa-e1-c16-c17-r2`
- Headline: **HONEST-FAIL** — C17 所有本地算子（force/energy/action）在真实 SDAA 上均因原代码 CPU 约束无法运行

## 1. 案例介绍

C17 模块（`src/tensorsph/wcsph/implicit_pressure.py`）对周期 WCSPH 压力系统提供三种局部 Jacobian 后端：`analytic`（解析式）、`finite_difference`（中心差分）、`ad`（`torch.func.jvp` 前向模式 AD）。

原 PR #1278 的验收证据全部来自 CPU（PyTorch 2.7.1+cpu）；本单在 `lbm_test:snap_1114` 镜像（torch 2.7.1 / torch_sdaa 3.1.1a3+gite3971b9 / SDAA Driver+Runtime 3.1.0）内尝试复验。

## 2. 测试过程

1. **只读检出**：`git -C /root/tensor-ecosystem/TensorSPH archive 55adf778e3caad0222a2eb991e3bf614b0a5d842` 打包，传至 99 宿主机 `/tmp/c17_sdaa_run/src_repo`。
2. **SDAA 通道**：通过 `run_remote.py` 经已批准通道起隔离容器 `docker run --device /dev/tcaicard<N> lbm_test:snap_1114`。
3. **测试范围**：Lattice sizes n=6,8,10,12,14,16（总粒子数 36-256），覆盖 `force`/`energy`/`action` 三种方法，三种后端 `analytic`/`fd`/`ad`。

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
| 6 | analytic | RUN | 1 | 1 |
| 6 | fd | RUN | 1 | 1 |
| 6 | ad | FAIL | - | - |
| 8 | analytic | RUN | 1 | 1 |
| 8 | fd | RUN | 1 | 1 |
| 8 | ad | FAIL | - | - |
| 10 | analytic | RUN | 1 | 1 |
| 10 | fd | RUN | 1 | 1 |
| 10 | ad | FAIL | - | - |

**注意**：`ad` 后端在 CPU 上也失败，因为 `torch.func.jvp`（前向模式 AD）在 SDAA 后端不可用。

## 4. 根因分析

C17 原代码中 `PeriodicPressure._check()` 方法硬编码要求 `x.device != self.mass.device`（即位置张量必须与质量张量在同一设备，而质量张量创建在 CPU 上）：

```python
def _check(self, x):
    if (x.shape != (len(self.mass), 2) or x.dtype != self.mass.dtype
            or x.device != self.mass.device or not bool(torch.isfinite(x).all())):
        raise ValueError('finite CPU FP64 positions (N,2) required')
```

此约束适用于 `force()`、`density()`、`action()`、`energy()`、`step()` 所有方法。因此 C17 的所有本地算子都无法在 SDAA 上运行。

此外，`ad` 后端依赖 `torch.func.jvp`（前向模式 AD），而 SDAA 后端不支持前向模式 AD（`AttributeError: 'function' object has no attribute 'graph'`）。

## 5. 结论

- **数值裁决**: NOT_RUN（所有 SDAA 算子因 CPU 约束失败）
- **性能裁决**: NOT_RUN（无 SDAA 计时数据）
- **资源裁决**: NOT_RUN（无 SDAA 运行）
- **阻塞项**: C17 原代码的 `PeriodicPressure._check()` 硬编码 CPU 约束，需修改源码才能上 SDAA

## 6. 修复建议

若要在 SDAA 上测试 C17，需要修改 `wcsph/implicit_pressure.py` 中的 `_check` 方法，移除 `x.device != self.mass.device` 约束，改为将质量张量也移到 SDAA 上，或改用 `x.device.type in ('cpu', 'sdaa')` 条件。

## TEST_RESULT

```
TEST_RESULT
  issue: cxs503/TensorSPH#1278
  parent_issue: cxs503/TensorPlatform#1405
  mission_id: m32109
  anchor: adnum-sdaa-e1-c16-c17-r2
  tested_sha: 55adf778e3caad0222a2eb991e3bf614b0a5d842
  source_repo: TensorSPH (PR #1278 merged)
  adapter_script: docs/adnum_sdaa/c17_1278/run_c17_sdaa.py
  host_orchestration: docs/adnum_sdaa/c17_1280/run_remote.py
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
    - PeriodicPressure._check() requires CPU FP64 positions (hardcoded in original code)
    - torch.func.jvp (forward AD) not supported on SDAA backend (graph attribute error)
  blocked_items: 
    - All PeriodicPressure methods (force/energy/action/step) blocked by CPU constraint
    - ad backend blocked by forward AD unavailability
  scope_note: C17 is a reference_model (periodic WCSPH pressure); NOT a full SPH solver
  reproduce:
    - git -C /root/tensor-ecosystem/TensorSPH archive 55adf778e3caad0222a2eb991e3bf614b0a5d842 | tar xzf - -C /tmp/c17_sdaa_run/src_repo
    - python3 docs/adnum_sdaa/c17_1278/run_remote.py lock
    - python3 docs/adnum_sdaa/c17_1278/run_remote.py stage <card>
    - python3 docs/adnum_sdaa/c17_1278/run_remote.py launch <card>
    - python3 docs/adnum_sdaa/c17_1278/run_remote.py poll <card>
    - python3 docs/adnum_sdaa/c17_1278/run_remote.py fetch <card>
    - python3 docs/adnum_sdaa/c17_1278/run_remote.py cleanup <card>
  artifacts: docs/adnum_sdaa/c17_1278/ (results.json, docker.log, device_info.txt)
```
