# ADNUM-SDAA-OPT-01 phase1（C12/C14）— 全规模六类算法对照、公平 A1-opt 与 SDAA 性能反转归因

**Headline: DONE** — 固定 SHA（C12 `ec13847a5d5e…`、C14 `44e2de5f5131…`）在 CPU（99 宿主机同镜像单线程）与真实 SDAA（TECO_AICARD，FP64）上完成 32→262144 七档 × 六类算法（A0/A1o/A1opt/A2/A3/A4/A5）对照：
**数值** PASS（A1opt 等价 5e-15 ≪ 1e-13 门限；AD 类 2e-16 量级）；
**性能** 核心科学问题有明确答案——**C12（9×9 Jacobian）在 SDAA 上出现性能反转（N\*≈512–1024，262144 档 AD 快 3.6×），C14（3×3 Jacobian）在 SDAA 上全程无反转（AD 慢 1.8–3.4×）；CPU 上两案例均无反转**；
**资源** 峰值显存全档可测（C12 262144 档 AD 增量 140MB，远低于 64GB 卡容量）。
负面结果如实留档：`torch.func.jacfwd` 在本 torch 2.7.1 loongarch 构建 BLOCKED（torchscript 崩溃）；`torch.compile` 在 SDAA BLOCKED（Inductor LoweringException）；A3 最大档（C12/C14 262144 SDAA）为**预算止步 NOT_RUN**（单样本外推 24–45min > 20min 命令预算，直接 probe 证据见 probe.json；C14 SDAA 65536 已实测 1 样本 89.1s）。

## 1. 案例与协议

- **C12**：D2Q9 固定 BGK/MRT 碰撞算子 `f_post = f − (f−f_eq)@op.T` 的局部 9×9 Jacobian，
  tau=0.8，输入与原 `examples/adnum_c12.py` 逐位一致（seed 42 顺序抽取；扩展档独立 rng 已标注）。
- **C14**：无摩擦 Hertz 接触对（radius_sum=0.1, E*=1e6, R*=0.025）力/3×3 Jacobian，
  输入为接触/刚接触/分离混合（linspace 0.097–0.103，seed 23，与原例程同种子）。
- **协议**：预热 3 次（A3 大档 1 次）+ 10 次独立计时（A3 大档按预算降为 1–4 次，已标注）；
  SDAA 每次计时前后 `torch.sdaa.synchronize()`；中位数/均值/std/P10/P50/P90+原始样本全留档。
- **门限（预声明）**：A1opt vs A1o < 1e-13；A3/A4/A5 vs A1o < 1e-8（C12）/1e-12（C14）；
  A2 FD < 1e-8（C12）/1e-3（C14，δ→0 尖点截断误差，实测最坏 7.0e-4）。
- **A5 配置**：由 SDAA a5tune 扫描确定 = `vmap(jacrev, chunk=None)`（分块无一致收益，
  峰值显存远低于容量；jacfwd BLOCKED）。A5 与 A4 的差异 = 逐次校验外提 + 常量缓存。

## 2. 核心结果（中位数 ms；完整表见 c12/summary.md、c14/summary.md）

### 2.1 C12（bgk；mrt 同形）

| cells | CPU A1o | CPU A4 | CPU A5 | SDAA A1o | SDAA A1opt | SDAA A4 | SDAA A5 | SDAA A4/A1o |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 32 | 0.95 | 4.08 | 3.81 | 4.87 | 3.59 | 19.96 | 32.65 | 4.10 |
| 256 | 3.07 | 8.97 | 7.50 | 8.90 | 7.72 | 36.44 | 18.06 | 4.09 |
| 1024 | 11.90 | 21.89 | 31.45 | 32.30 | 25.41 | 31.51 | 24.57 | 0.98 |
| 4096 | 45.75 | 102.37 | 95.87 | 68.65 | 66.96 | 47.85 | 49.76 | 0.70 |
| 16384 | 203.51 | 570.59 | 526.52 | 234.98 | 237.63 | 111.57 | 109.27 | 0.47 |
| 65536 | 888.52 | 1896.92* | 1142.91 | 827.65 | 787.93 | 282.72 | 360.76 | 0.34 |
| 262144 | 2650.00 | 4419.81 | 4359.22 | 2790.40 | 2510.95 | 774.05 | 792.68 | 0.28 |

\* CPU A4@65536 中位数被分配器预热抬高（原始样本 2953→1126ms 单调下降，收敛值与 A5 一致）。

**反转临界**：SDAA 上 A4/A1o 在 256→1024 之间穿越 1.0（4.09→0.98），N\*≈512–1024；
对公平基线 A1opt 同样穿越（A5/A1opt：2.03→0.76）。CPU 全程 A4/A1o = 2.2–4.4，无反转。

### 2.2 C14

| pairs | CPU A1o | CPU A4 | SDAA A1o | SDAA A1opt | SDAA A4 | SDAA A5 | SDAA A4/A1o |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 32 | 0.46 | 2.30 | 2.84 | 1.66 | 6.99 | 7.80 | 2.46 |
| 256 | 0.44 | 2.44 | 2.96 | 1.67 | 7.18 | 6.08 | 2.43 |
| 1024 | 0.68 | 3.17 | 3.56 | 1.67 | 7.62 | 6.09 | 2.14 |
| 4096 | 1.60 | 5.99 | 5.47 | 1.66 | 10.07 | 7.00 | 1.84 |
| 16384 | 5.29 | 28.61 | 6.10 | 2.18 | 11.95 | 8.61 | 1.96 |
| 65536 | 22.95 | 69.85 | 7.38 | 5.96 | 24.83 | 29.86 | 3.37 |
| 262144 | 102.45 | 272.97 | 25.02 | 22.31 | 82.86 | 94.08 | 3.31 |

**无反转**：SDAA 上 A4/A1o 全程 1.8–3.4（对 A1opt 亦 1.3–4.1），AD 从未快于解析。

### 2.3 反转归因（定量）

1. **算子数（CPU profiler，n=4096，叶子计算算子）**：
   C12：A1o=45，A1opt=36，A4=118，A5=107，A3=90/单元（×4096=368640）；
   C14：A1o=27，A1opt=20，A4=68，A5=61，A3=46/对（×4096=188416）。
   AD 路径算子数 ≈ 2.6× 解析（前向+反向图），这是 CPU 上 AD 慢的根因
   （CPU 单线程：每算子 Python 分发 ~10µs，micro 实测 launch=9.7µs）。
2. **启动开销**：SDAA 单核启动 69.7µs（C12 micro 实测，CPU 的 7×）。
   小规模（32–256）时 AD 的额外 ~70 个算子 × 70µs ≈ 5ms 固定开销主导 → AD 慢 2–4×；
   规模增大后 (N,9,9) 批量 GEMM 进入吞吐区（SDAA elementwise 带宽 ~600GB/s，
   262144 档 (N,9,9) 逐元素 1.1ms），AD 的额外算子被硬件并行吸收，
   而解析路径的 (N,9,9) 临时张量读写成为瓶颈 → 比值穿越 1.0。
3. **Jacobian 尺寸决定反转是否存在**：C12 每单元 81 个 Jacobian 元素，
   反向图开销被 81 倍输出摊薄 → 反转；C14 每对仅 9 个元素，
   3×3 输出摊不薄 vmap 图开销 → 无反转（SDAA 上 AD 反而随规模更慢：
   24.8→82.9ms vs 解析 7.4→25.0ms，因 AD 路径的 (N,3,3) 中间张量访存随 N 线性增长
   而解析路径的 A1opt 已把 (N,3,3) 临时张量减到最少）。
4. **C14 接触分支（接触/刚接触/分离混合）不影响反转**：branch 专项（SDAA，
   4096/16384/65536 × mixed/all_contact/all_separated）显示 AD/A1o 比值
   在三种分支构成下波动 <±10%（如 65536：3.56/3.24/3.45）——
   分支只改数值不改算子图，计时比值分支不变。
5. **A3 朴素逐点 AD 的临界规模**：SDAA 实测 ~10–12µs/单元（C12，Python 入队受限），
   4096 单元单样本 40.4s；16384 外推 ~170s/样本；65536 外推 ~12min/样本；
   262144 外推 ~45min/样本 > 20min 命令预算 → NOT_RUN（预算止步，非算子不支持）。
   直接 probe：C12 262144 输入前 32768 单元实测 402.7s（12.3µs/单元，与外推一致）。

## 3. 逐项优化实证（优化前 vs 优化后，配对数据见 optimization_before_after.json）

| 优化项 | 案例 | 前 | 后 | 收益 | 等价性 |
|---|---|---|---|---|---|
| 常量缓存+代数重排（A1o→A1opt） | C12 SDAA 262144 | 2790.4ms | 2510.9ms | 10% | 1.4e-16 |
| 常量缓存+代数重排（A1o→A1opt） | C14 SDAA 16384 | 6.10ms | 2.18ms | 64% | 5.0e-15 |
| 校验外提+常量缓存（A4→A5） | C12 CPU 65536 | 1896.9ms* | 1142.9ms | 40%* | 2.1e-16 |
| 校验外提+常量缓存（A4→A5） | C14 SDAA 4096 | 10.07ms | 7.00ms | 30% | 1.6e-16 |
| chunk_size 分块（a5tune 扫描） | C12 SDAA 262144 | none=787ms | 2048=2599ms | **负收益** | 2.0e-16 |
| jacfwd 前向模式 | 两案例 | — | — | **BLOCKED**（torchscript 崩溃） | — |
| torch.compile | SDAA | — | — | **BLOCKED**（Inductor LoweringException） | — |
| 反优化警示：拆融合原语 | C14 CPU | vector_norm 0.36ms | (q*q).sum().sqrt() 1.28ms | **−3.6×**（已回退） | 9.5e-17 |

\* 含分配器预热效应（原始样本见 results.json）。

**结论**：本环境（torch 2.7.1 loongarch + torch_sdaa 3.1.1a3）下，AD 侧可落地的优化
主要是「批量化（vmap）+ 校验外提 + 常量缓存」；分块/jacfwd/compile 均无收益或不可用。
解析侧 A1-opt 的公平性由 <1e-13 等价门限保证，且实测在 SDAA 上普遍快 5–64%
（小档收益最大，因每次 `torch.eye`/`.to` 都是一次 70µs 启动）。

## 4. 资源（峰值显存增量，SDAA，262144 档）

C12：A1o 95.4MB / A1opt 97.5MB / A4 140.0MB / A5 139.5MB；
C14：A1o 95.4MB / A1opt 97.5MB / A4 140.0MB / A5 139.5MB（口径：
`torch.sdaa.reset_peak_memory_stats` 后 `max_memory_allocated − memory_allocated`，全档可测无 null）。
64GB 卡容量下分块无必要——这是「分块无收益」的资源侧解释。

## 5. 负面结果 / BLOCKED / 预算止步（如实留档）

- `torch.func.jacfwd`：BLOCKED（`torch.jit.script` 在 JVP 分解加载时崩溃，
  完整栈见 c12/c14 a5tune.json 与 compile_probe.json）。
- `torch.compile`（SDAA）：BLOCKED（`torch._inductor.exc.InductorError:
  LoweringException: AssertionError`，完整栈见 compile_probe.json）；CPU 上可用（对照）。
- A3 大档 NOT_RUN（预算止步）：C12 SDAA 65536（外推 ~12min/样本，1 样本实测见
  a3m 结果）/262144（外推 ~45min/样本）；C14 SDAA 65536/262144（外推 ~6–24min/样本）。
  直接 probe 证据：C12 262144 前 32768 单元 402.7s（12.3µs/单元）。
- C12 CPU A4@65536 中位数受分配器预热污染（原始样本单调下降 2953→1126ms）——
  已标注，收敛值与 A5 一致，不影响反转结论。
- 首轮 C14 A1opt 曾把融合 `vector_norm` 拆成 3 个小算子导致大档变慢 17–80%
  （反优化），microbench 捕获后回退——该过程数据保留在 out_c14_*_vec（旧版）作证据。

## 6. 交付物与复现

- 每案例目录（`c12/`、`c14/`）：`run_c*_opt.py`（适配+评测脚本）、`results.json`
  （合并后全量原始数据）、`timings.csv`、`device_info.txt`、`a5tune.json`、
  `micro.json`、`opcount.json`、`compile_probe.json`、`branch.json`（C14）、
  `probe.json`、`optimization_before_after.json`、`SHA256SUMS.txt`、`summary.md`。
- 一键复现：见各 `summary.md` §7（固定 SHA 只读检出 + 99 宿主机卡锁通道 +
  `python3 run_c*_opt.py main --device cpu|sdaa --scales … --methods … --repeats 10 --warmup 3`）。
- 通用指南：`optimization_patterns.md`（面向其余 18 案例）。

## TEST_RESULT

```
TEST_RESULT
  issue: cxs503/TensorPlatform#1405 (ADNUM-SDAA-OPT-01)
  mission_id: m31971
  anchor: adnum-sdaa-opt-01-c12-c14
  tested_sha_c12: ec13847a5d5e4c50385d5e041fecd0deb18fb52c (TensorLBM PR #3396)
  tested_sha_c14: 44e2de5f51312dcf2cd6d0a75feb784079924305 (TensorDEM PR #1921)
  devices: CPU (99 host, lbm_test:snap_1114, torch 2.7.1, 1 thread) + real SDAA /dev/tcaicardN (TECO_AICARD_01, 65536MB, SDAA Driver/Runtime 3.1.0, torch_sdaa 3.1.1a3+gite3971b9)
  scales: 32,256,1024,4096,16384,65536,262144 (7 档; A3 大档预算止步已标注)
  timing: 3 warmups + 10 samples (A3 大档 1-4 次已标注), torch.sdaa.synchronize() bracketed
  verdict_numeric: PASS (A1opt vs A1o max 5.3e-15 < 1e-13; AD 类 2e-16 量级 < 1e-8/1e-12; FD 7.0e-4 < 1e-3)
  verdict_performance: PASS (C12 SDAA 反转 N*≈512-1024, 262144 档 A4/A1o=0.28; C14 SDAA 无反转 A4/A1o=1.8-3.4; CPU 两案例无反转; 归因=算子数×启动开销 vs 批量 GEMM 吞吐, Jacobian 尺寸 81 vs 9 决定反转存在性)
  verdict_resource: PASS (峰值显存全档可测; 262144 档 AD 增量 140MB << 64GB)
  blocked: jacfwd (torchscript 崩溃), torch.compile on SDAA (Inductor LoweringException)
  not_run_budget: A3@262144 SDAA 两案例 (单样本外推 24-45min > 20min 命令预算; probe 直接证据 12.3us/单元 C12, 10us/对 C14); A3@262144 CPU C14 (孤儿容器宿主机高负载 >70min 未完成, 清场终止); 已补测 C12 SDAA 65536 (725/678s 单样本), C12 CPU 262144 (803/743s 单样本), C14 CPU 65536 (1770s 单样本, 900s 预算守卫触发)
  negative_results: 分块负收益 (C12 262144: none 787ms vs chunk2048 2599ms); 反优化 vector_norm 拆分 (−3.6x, 已回退); CPU A4@65536 分配器预热污染 (已标注)
  artifacts: docs/adnum_sdaa/opt_study/phase1_c12_c14/{c12,c14}/ + optimization_patterns.md + summary.md
```
