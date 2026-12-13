# 通用高性能 AD 与公平 A1-opt 优化指南（ADNUM-SDAA-OPT-01 phase1 提炼）

> 来源：C12（D2Q9 碰撞 Jacobian 9×9）与 C14（Hertz 接触对 Jacobian 3×3）在
> CPU（loongarch64 单线程）与真实 SDAA（TECO_AICARD，FP64）上的全规模
> （32→262144）六类算法对照实证。面向其余 18 个 ADNUM 案例复用。
> 所有数字均可在 `phase1_c12_c14/c12|c14/` 的 JSON 工件中溯源（零手抄）。

## 0. 六类算法对照体系（每案例必须配齐，不适用项写明原因）

| 代号 | 定义 | 实现要点 |
|---|---|---|
| A0 | 纯前向（无导数） | 原仓前向算子原样调用，作为 T0 基线 |
| A1o | 原仓解析实现 | 逐位复用源仓函数，零修改 |
| A1opt | 充分优化的公平解析基线 | 见 §1；数值等价门限 **<1e-13**（预声明） |
| A2 | 中心差分 FD | 仅作数值校验/无导数对照；门限按截断误差预声明（C14 取 1e-3，因 δ→0 尖点 F''~δ^-0.5 发散） |
| A3 | 朴素逐点反向 AD | Python 循环逐单元 `jacrev`；大档用预算守卫（单样本超时即止步并记录临界规模） |
| A4 | 结构化 AD | `vmap(jacrev)`（原仓 ad 后端原样） |
| A5 | SDAA 优化后 AD | 基于真实剖析的 A4 优化版；必须给优化前/后配对数据 + 等价误差 |

**公平性铁律**：同一物理问题/离散格式/初边值/精度（FP64 主线）/收敛判据/输出维度/硬件；
严禁靠减算量、降精度、放宽阈值、删不利数据制造虚假加速。
**指标口径**：AD 耗时比 = T_AD/T_A1opt；AD 加速比 = T_A1opt/T_AD；正反向开销比 = (Tf+Tb)/T0。
3× 目标仅适用于标量目标一阶正反向，不得套用于完整局部 Jacobian。

## 1. A1-opt 优化清单（按实测收益排序）

1. **常量缓存（预分配）**：设备常量（方向矩阵 C、权重 W、单位阵 EYE、固定算子 op）
   在构造期 `.to(device, dtype)` 一次，计时区内零构造。
   实测：C14 SDAA 16384 档 A1opt 比 A1o 快 64%（每次 `torch.eye`/`.to` 都是一次启动）。
2. **代数重排去大临时张量**：
   - C12：`b@(C-u).T → b@C.T − (b@u)[:,None]`（去 (N,9,9) 临时）；
     `eye − op@(eye−jeq) → eye − op + op@jeq`（去 (N,9,9) 临时）。
   - C14：`−k·nn + (mag/r)·(eye−nn) → (mag/r)·eye + (−k−mag/r)·nn`（去 (N,3,3) 临时）。
   实测：C12 CPU 262144 档快 2.4%；C14 SDAA 262144 档快 11%。
3. **校验外提**：逐次调用的 `isfinite/all/rho 检查` 移到构造期（输入只校验一次）。
   实测：C12 65536 档省 ~25ms（2%）——小，但免费。
4. **反优化警示（实测踩坑）**：把融合原语拆成小算子会**变慢**。
   C14 中 `(q*q).sum(-1).sqrt()` 比 `torch.linalg.vector_norm` 慢 3.6×（loongarch CPU 构建，
   小维归约未向量化）。**优化前先 microbench 每个候选替换**，等价性 <1e-13 且更快才采纳。

## 2. AD 侧优化清单（A4 → A5）

1. **批量化（vmap）是最大杠杆**：A3（逐点循环）→ A4（vmap）在 CPU 上 4096 档
   C12 快 ~10×（10.4s → 0.10s）；SDAA 上收益更大（启动开销被摊薄）。
   任何案例的 A3→A4 都应按此预期量级核对。
2. **chunk_size 分块**：SDAA 64GB 卡上，C12/C14 在 ≤262144 规模峰值显存
   （≤140MB）远低于容量，分块**无一致收益**（C12 262144：none 787ms 最优，
   chunk=2048 反而 2599ms）。**只有当峰值显存接近容量时才启用分块**，
   且必须扫描（none/小/中/大）取实测最优。
3. **jacfwd vs jacrev**：本环境（torch 2.7.1 loongarch + torch_sdaa 3.1.1a3）
   `torch.func.jacfwd` 触发 `torch.jit.script` 崩溃（JVP 分解加载失败）——**BLOCKED**，
   完整栈已留档。其余案例先做 32 规模 probe，不可用即如实记 BLOCKED，不得静默省略。
4. **torch.compile**：SDAA 上 probe 结果见 `compile_probe.json`（本环境不可用则记 BLOCKED）。
5. **预分配输出缓冲**：vmap(jacrev) 路径无用户可控输出缓冲，本项 N/A（已验证，非遗漏）。

## 3. 性能反转（CPU 慢 / SDAA 快）归因框架

- **CPU 上 AD 慢于解析的根因**：反向图深度 × Python 调度。vmap(jacrev) 的
  前向+反向算子数 ≈ 2× 前向（C12 实测 compute 算子：A1o 45 vs A4 117 @4096），
  且 CPU 单线程下每个算子都有 Python 分发开销；解析路径算子少且无图。
- **SDAA 上反转的根因**：启动开销摊薄 + 批量 GEMM 吞吐。SDAA 小核启动开销
  （micro.json 实测）× 算子数 在小规模时主导（A4@32 比 A1o 慢 2–4×）；
  规模增大后 (N,9,9) 批量 GEMM 进入吞吐区，AD 的额外算子被硬件并行吸收，
  而解析路径的 (N,9,9) 逐元素临时张量读写成为瓶颈 → 比值穿越 1.0。
- **临界规模 N\***：C12 SDAA 上 A4/A1o 在 256→4096 之间穿越（与 c12_1409 一致）；
  对 A1opt（公平基线）的穿越点见 results.json 比值列。C14 接触分支（接触/刚接触/分离混合）
  对 AD/解析比值的影响见 branch.json（分支只改数值不改算子图，预期影响小——实测确认）。
- **A3 的临界规模**：逐点 AD 在 SDAA 上 ~11ms/单元（C12，启动受限），
  16384 单元单样本 ~3min、262144 单元单样本外推 ~48min > 20min 命令预算 →
  大档 NOT_RUN 是**预算止步**，不是算子不支持（如实区分）。

## 4. 计时与测量纪律（本单执行口径）

- 预热 3 次（A3 大档 1 次）+ 10 次独立计时；SDAA 每次计时前后 `torch.sdaa.synchronize()`。
- 输出中位数/均值/std/P10/P50/P90 + 原始样本（timings.csv）。
- **大档分配器预热效应**：65536+ 规模前几个样本可能含显存池扩张（C12 CPU A4@65536
  原始样本 2953→1126ms 单调下降），中位数会被抬高——**必须看原始样本**，
  必要时加大预热并在报告中注明。
- 峰值显存：`torch.sdaa.reset_peak_memory_stats()` 后 `max_memory_allocated − memory_allocated`。
- 算子计数：CPU profiler 计 aten 叶子计算算子（排除 as_strided/resolve_conj/select 等
  视图/元数据算子——bmm 内部子算子会被 profiler 归因到父算子，直接数 total 会虚高 ~10×）。
- 启动开销分解：T ≈ n_compute_ops × t_launch（micro.json 实测）+ 计算/访存残差。

## 5. 每案例交付清单（机器生成，零手抄）

`results.json`（全量原始数据）· `timings.csv` · `device_info.txt` ·
`a5tune.json`（chunk/mode 扫描）· `micro.json`（启动开销/GEMM 吞吐）·
`opcount.json`（算子计数）· `compile_probe.json` · `optimization_before_after.json` ·
`SHA256SUMS.txt` · `summary.md`（含 TEST_RESULT 块与一键复现命令）·
负面结果/BLOCKED 如实留档（jacfwd BLOCKED、A3 大档预算止步等）。
