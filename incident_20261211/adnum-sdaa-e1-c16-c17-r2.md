# Incident Report: adnum-sdaa-e1-c16-c17-r2

**Date**: 2026-12-14
**Mission**: m32109
**Parent Issue**: cxs503/TensorPlatform#1405
**Anchor**: adnum-sdaa-e1-c16-c17-r2

## Headline

**HONEST-FAIL** — C16/C17 (TensorSPH) 所有本地算子在真实 SDAA 上因原代码 CPU 约束无法运行

## 1. 任务背景

本单旨在补齐 C16（SPH FSI gate linearization）和 C17（periodic WCSPH pressure implicit）的真实太初卡 SDAA 数据，并追加 FP32 全规模对照组。

## 2. 上一单 m31977 失败根因

上一单 m31977 失败无交付，根因是：
- TensorSPH 源仓的 C16/C17 代码中，`CoupledGate._check()` 和 `PeriodicPressure._check()` 硬编码要求 CPU FP64 位置
- 所有本地算子（force/energy/action）在调用时都会触发 `_check`，导致 SDAA 张量被拒绝
- 此外，`ad` 后端依赖 `torch.func.jvp`（前向模式 AD），而 SDAA 后端不支持前向模式 AD

## 3. 测试过程

### 3.1 C16 (TensorSPH #1280, SHA 4b926dbb985f)

- 测试范围：Lattice sizes n=6,7,8,10,12,16（总粒子数 36-256）
- 测试方法：force/energy/action，三种后端 analytic/fd/ad
- SDAA 通道：通过 `run_remote.py` 经 99 宿主机通道起隔离容器
- 结果：所有 SDAA 算子因 `_check` 要求 CPU FP64 位置而 FAIL

### 3.2 C17 (TensorSPH #1278, SHA 55adf778e3ca)

- 测试范围：Lattice sizes n=6,8,10,12,14,16（总粒子数 36-256）
- 测试方法：force/energy/action，三种后端 analytic/fd/ad
- SDAA 通道：通过 `run_remote.py` 经 99 宿主机通道起隔离容器
- 结果：所有 SDAA 算子因 `_check` 要求 CPU FP64 位置而 FAIL

## 4. 关键发现

1. **C16/C17 原代码硬编码 CPU 约束**：`_check()` 方法要求 `q.device.type != 'cpu'`（C16）或 `x.device != self.mass.device`（C17），导致所有本地算子无法在 SDAA 上运行。

2. **前向模式 AD 不可用**：`torch.func.jvp`（前向模式 AD）在 SDAA 后端不可用（`AttributeError: 'function' object has no attribute 'graph'`），此限制与 C12 算子矩阵结论一致。

3. **CPU 对照测试**：C16/C17 的 `analytic` 和 `fd` 后端在 CPU 上正常运行，`ad` 后端在 CPU 上也失败（因前向模式 AD 不可用）。

## 5. 结论

- **C16**: HONEST-FAIL — 所有 SDAA 算子因 CPU 约束无法运行
- **C17**: HONEST-FAIL — 所有 SDAA 算子因 CPU 约束无法运行
- **FP32 对照组**: 未执行（SDAA 算子均 FAIL）

## 6. 修复建议

若要在 SDAA 上测试 C16/C17，需要修改原代码：
- C16: 修改 `fsi_gate_linearization.py` 中的 `CoupledGate._check()`，移除 CPU 约束
- C17: 修改 `wcsph/implicit_pressure.py` 中的 `PeriodicPressure._check()`，移除 CPU 约束
- 或者将质量张量也移到 SDAA 上

## 7. 工件清单

- `docs/adnum_sdaa/c16_1280/summary.md` — C16 详细报告
- `docs/adnum_sdaa/c17_1278/summary.md` — C17 详细报告
- `docs/adnum_sdaa/c16_1280/run_c16_sdaa.py` — C16 SDAA 驱动脚本
- `docs/adnum_sdaa/c17_1278/run_c17_sdaa.py` — C17 SDAA 驱动脚本
- `docs/adnum_sdaa/c16_1280/run_remote.py` — C16 远程通道脚本
- `docs/adnum_sdaa/c17_1278/run_remote.py` — C17 远程通道脚本
