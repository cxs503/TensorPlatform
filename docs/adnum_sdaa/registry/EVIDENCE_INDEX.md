# ADNUM-SDAA-00 证据索引（registry 级，m31970）

> 总任务 `cxs503/TensorPlatform#1405` · 锚点 `adnum-sdaa-00-registry-spec`
> 本目录 = 20 案例权威登记表 + 统一评测框架 + 真实 SDAA 算子兼容性基线。
> 全部产物机器生成（零手抄）；已有 `c12_1409` / `c14_1410` 资产只读引用，未做任何修改。

## 1. 本目录产物

| 文件 | 性质 | 生成方式 |
|---|---|---|
| `cases_registry.json` | 20 案例权威登记表（40 位 SHA / 代码入口 / 测试入口 / CPU 证据边界 / scope） | `gen_registry.py`（生成时 `git rev-parse` 逐条复核，20/20 通过） |
| `gen_registry.py` | 登记表生成器 | 人工编写（规格），数值零手抄 |
| `schema_results.json` | 统一结果 Schema（JSON Schema 2020-12 子集） | 人工编写（规格） |
| `bench_harness.py` | 可复用评测公共模块（设备断言/同步计时/驻留校验/峰值显存/A0–A5 指标/SHA256SUMS/算子探针） | 人工编写（规格） |
| `test_bench_harness.py` | 单测（18 项，CPU 可跑，SDAA 路径有守卫） | 人工编写；`python3 test_bench_harness.py` → 0 failed |
| `probe_sdaa_ad_ops.py` | 真实 SDAA 算子/精度兼容性微基准探针（容器内执行） | 人工编写（规格） |
| `run_probe_sdaa.py` | 99 宿主机通道本地驱动（lock/stage/launch/poll/fetch/cleanup 六步，凭据经已批准通道文件导入，仓内零秘密） | 人工编写（规格） |
| `sdaa_env_baseline.json` | 环境基线 + 全算子矩阵原始数据（真实 SDAA card 0 实测） | `probe_sdaa_ad_ops.py` 直接写出 |
| `sdaa_ops_matrix.md` | 算子矩阵人读版（FP64/FP32 × 16 算子：可用性/静默回退/延迟/报错） | `gen_ops_matrix.py` 从 JSON 注入 |
| `gen_ops_matrix.py` | 矩阵生成器 | 人工编写（规格） |
| `probe_out/` | 探针原始工件（probe.log 原始日志、PROBE_RC、docker.log） | 容器 /out 取回 |
| `SHA256SUMS.txt` | 本目录全部文件 SHA256 | `bench_harness.write_sha256sums()` |

## 2. 已有真实 SDAA 资产（只读引用，未修改）

| 资产 | 案例 | 裁决 | 位置 |
|---|---|---|---|
| `docs/adnum_sdaa/c12_1409/` | C12 LBM BGK/MRT 碰撞 Jacobian（TensorLBM #3396，SHA `ec13847a5d5e…`） | DONE（数值/性能/资源三项 PASS） | 本仓 `docs/adnum_sdaa/c12_1409/`（mission m31691） |
| `docs/adnum_sdaa/c14_1410/` | C14 DEM Hertz 接触力/切线（TensorDEM #1921，SHA `44e2de5f5131…`） | DONE（数值/性能/资源三项 PASS） | 本仓 `docs/adnum_sdaa/c14_1410/`（mission m31754） |

两资产与 `cases_registry.json` 的 `existing_sdaa_assets` 字段一一对应；
其 `SHA256SUMS.txt` 各自独立，本目录的 `SHA256SUMS.txt` 不覆盖它们。

## 3. 20 案例进度表（SDAA 维度）

| 案例 | 仓 / Issue | scope | CPU 证据 | SDAA 状态 |
|---|---|---|---|---|
| C01 | TensorBench #33 | reference_model | adnum_wave1 README（72+24 配置） | NOT_RUN |
| C02 | TensorFEM #1540 | local_operator | adnum_r2_element_energy.md | NOT_RUN |
| C03 | TensorFEM #1542 | local_operator | adnum_c03_cpu_evidence.json | NOT_RUN |
| C04 | TensorFEM #1543 | local_operator | adnum_c04_j2.md | NOT_RUN |
| C05 | TensorFEM #1546 | local_operator | adnum_c05_shallow_shell.md | NOT_RUN（Hessian 前向路径受 SDAA 限制，见矩阵 §4.3） |
| C06 | TensorFEM #1545 | local_operator | adnum_c06_phase_field.md | NOT_RUN |
| C07 | TensorBench #33 | reference_model | 同 C01（敏感性/内存臂） | NOT_RUN |
| C08 | TensorDG #975/#976 | reference_model | adnum_c08_implicit_burgers.md + matrixfree_r2.md | NOT_RUN |
| C09 | TensorFVM #1607 | reference_model | adnum_c09_periodic_mac.md | NOT_RUN |
| C10 | TensorDG #977 | local_operator | adnum_c10_euler_linearization.md | NOT_RUN |
| C11 | TensorDG #983 | reference_model | adnum_c11_ader_burgers.md | NOT_RUN |
| C12 | TensorLBM #3396 | local_operator | adnum_c12_collision_stability.md | **DONE**（c12_1409） |
| C13 | TensorLBM #3439 | local_operator | adnum_c13_bfl.md | NOT_RUN |
| C14 | TensorDEM #1921 | local_operator | adnum_c14_hertz_implicit.md | **DONE**（c14_1410） |
| C15 | TensorDEM #1933 | local_operator | adnum_c15_bond_event.md | NOT_RUN |
| C16 | TensorSPH #1280 | local_operator | adnum_c16_coupled_gate.md | NOT_RUN |
| C17 | TensorSPH #1278 | reference_model | adnum_c17_implicit_pressure.md（CPU FP64 only） | NOT_RUN |
| C18 | TensorBEM #1356 | local_operator | adnum_c18_bem_directional.md | NOT_RUN |
| C19 | TensorFEM #1544 | reference_model | adnum_c19_thermoelastic.md | NOT_RUN |
| C20 | TensorPhysics #630 | local_operator | adnum_c20_nonlinear_added_mass.md | NOT_RUN |

**边界声明**：14 个 local_operator + 6 个 reference_model + 0 个 full_solver。
后续任何 SDAA 单不得把局部算子/参考模型结论外推为完整求解器或工程验收结论。

## 4. 真实 SDAA 算子基线要点（详见 `sdaa_ops_matrix.md`）

- 环境：真实 `/dev/tcaicard0`（teco-smi 1.15.0，Driver/Runtime 3.1.0，Torch-SDAA 3.1.1a3+gite3971b9，torch 2.7.1，loongarch64）；FP64/FP32 均原生支持，**未检测到任何静默 CPU 回退**。
- 算力：matmul 1024³ FP64 ≈ 61 GFLOPS vs FP32 ≈ 1254 GFLOPS（FP32 快约 20 倍）；copy 带宽 ≈ 245 GB/s（dtype 无关）。
- FP64 可用：`autograd.grad` / `autograd.functional.jvp` / `vjp` / `torch.func.vmap` / `jacrev` / `einsum` / `bmm` / `matmul` / `linalg.solve` / `lu` / `cholesky` / `svd` / `scatter_add` / `index_add`（15/16）。
- **不可用（负面结果，保留完整报错栈于 `sdaa_env_baseline.json`）**：
  - `torch.func.jacfwd` / `hessian`（FP64 与 FP32 均报 `'function' object has no attribute 'graph'`）→ 前向模式 AD 在 SDAA 后端不可用；
  - `torch.compile`（Inductor lowering 失败）→ A5 优化不得依赖 compile；
  - FP32 `torch.func.jacrev`（TecoBLAS 内部断言失败）→ 反向 AD 仅 FP64 可用，FP32 组不得替代 FP64 验收。
- `linalg.svd` 可用但慢（64×64 约 130 ms），大矩阵档须预评估。

## 5. 复现

```sh
# 单测（CPU）
python3 docs/adnum_sdaa/registry/test_bench_harness.py
# 登记表（本地只读 git 复核）
python3 docs/adnum_sdaa/registry/gen_registry.py
# 真实 SDAA 探针（需 99 宿主机通道；凭据经已批准通道文件，仓内零秘密）
cd docs/adnum_sdaa/registry
CARD=$(python3 run_probe_sdaa.py lock)
python3 run_probe_sdaa.py stage $CARD
python3 run_probe_sdaa.py launch $CARD
python3 run_probe_sdaa.py poll $CARD      # 轮询至 DONE
python3 run_probe_sdaa.py fetch $CARD
python3 run_probe_sdaa.py cleanup $CARD   # 必须执行：删容器/临时目录/释放卡锁
python3 gen_ops_matrix.py
```
