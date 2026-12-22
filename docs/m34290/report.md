# IN422-W4-N07 — 跨库保守映射原语成熟化（GAP-CROSS-MAP 文档级 → 实现级）

**节点**：`IN422-W4-N07`  **仓库**：TensorPlatform  **包**：`tools/cross_library_mapping/`（version 1.0.0）  **mission**：34290  **分支**：`agent/m34290`

**产物**：`tools/cross_library_mapping/{primitive,verification}.py`、`tests/test_cross_library_mapping.py`（20 用例全过）、`benchmarks/verified/cross_library_mapping/{case.json,run_benchmark.py,results.json,verdict.json}`、`docs/m34290/`（本报告）。

**判据**：C1..C6 六项机器判据全部通过（`all_passed=true`，见 `benchmarks/verified/cross_library_mapping/verdict.json`）。

---

## ① 案例介绍：一个原语、三种模式、一条误差链

多物理场耦合（DEM 碎冰场 → RANS 流场）真正会无声出错的地方在**交接**：两个解算器各自按自己的离散化推进，却要交换一个守恒量（动量、能量、通量）。任何一本账不平，泄漏掉的量在下一步就会被当成物理源项，而且**与真实物理不可区分**——所以交接面必须自带一个**可机器裁决的保守映射原语**，而不是靠事后比对。

本节点把 *GAP-CROSS-MAP*（文档级缺口：TensorDEM 颗粒场 → TensorLBM 欧拉场的动量/质量守恒映射，误差 <1%）成熟化为**实现级原语**：一个可复用的保守映射算子，带三种声明模式、一个任务定义的全局守恒误差、一条 1:1→1:100 跨尺度收敛链。

| 参数 | 值 |
|---|---|
| 几何 | 单位正方形 [0,1]²，均匀 box 网格 |
| 解析场（精度探针） | `sin(πx)·cos(πy)`（零总积分） |
| 守恒探针（密度场） | `2 + sin(πx)·cos(πy)`（严格正、非零总积分） |
| 三种模式 | `vwa`（体积加权平均）/ `flux`（通量守恒）/ `energy`（能量守恒） |
| 全局守恒误差 | `epsilon_global = |Q_target − Q_source| / |Q_source|` |
| 跨尺度 | 源:目标 = 1:1 → 1:100（源 100² 倍细于目标） |
| 参考值 | Gauss-Legendre 6 点单元平均（独立于单元中心采样） |

**为什么纯 `sin(πx)·cos(πy)` 不能做守恒探针**：它在单位正方形上的总积分为零（∫sin(πx)dx = 2/π，∫cos(πy)dy = 0），相对守恒误差无定义。因此守恒判据（C1/C3/C6）用严格正的 `2+sin·cos`，精度判据（C2/C4）用纯 `sin·cos`——两者是同一场形的两个探针，互不混淆。

## ② 怎么做的

**原语（`primitive.py`）**：`CrossLibraryConservativeMap` 包装 `tools.field_mapper.conservative.ConservativeMap`（精确交叠算子，保守由构造），加三层：
1. **模式词表** `MappingMode`：`vwa→DENSITY`（守恒 `Σf·V`）、`flux→EXTENSIVE`（守恒 `Σf`）、`energy→DENSITY`（守恒 `Σf·V`，单独声明以便能量账独立审计）；
2. **任务定义的 `epsilon_global`**：`|Q_target−Q_source|/|Q_source|`，零总积分时退化为绝对差（C5 要求）；
3. **可分离 box 快路径** `separable_box_map`：2-D 交叠 = 两个 1-D 交叠之积，沿两轴做两次矩阵乘，**不物化** `n_src×n_dst` 稠密矩阵——1:100 行（源 2.56M 单元）毫秒级跑完，且与稠密算子**数学恒等**（测试 1:1/1:4 逐点验证）。

**验收（`verification.py`）**：C1..C6 六判据一次跑齐，数字全部从算子重算（零手抄），落 `verdict.json`。

**工具链**：numpy 2.4.6（矩阵乘/交叠）、pytest（20 用例）、matplotlib（2 图）。

## ③ 计算结果（程序化注入，零手抄）

### 3.1 判据总表（`results.json` 原样）

| 判据 | 度量 | 阈值 | 实测 | 结论 |
|---|---|---|---|---|
| C1_vwa | epsilon_global | 1e-2 | 0.000e+00 | PASS |
| C1_flux | epsilon_global | 1e-2 | 0.000e+00 | PASS |
| C1_energy | epsilon_global | 1e-2 | 0.000e+00 | PASS |
| C2 | epsilon_L2 vs 单元平均 | 2e-2 | 8.036e-04 | PASS |
| C3 | epsilon_global（恒等） | 1e-12 | 0.000e+00 | PASS |
| C4_monotone | 单调收敛 | — | true | PASS |
| C4_max_eps_l2 | 最细档 epsilon_L2 | 2e-2 | 7.784e-04 | PASS |
| C5_uniform | 相对差 | 1e-12 | 0.000e+00 | PASS |
| C5_zero | 绝对差 | 1e-15 | 0.000e+00 | PASS |
| C6_momentum | 分量最大 epsilon_global | 1e-2 | 1.850e-16 | PASS |

### 3.2 跨尺度收敛链（1:1 → 1:100，vwa 模式）

| 比例 | 源单元 | 目标单元 | epsilon_global | epsilon_L2 |
|---|---|---|---|---|
| 1 | 256 | 256 | 0.000e+00 | 7.784e-04 |
| 2 | 1024 | 256 | 0.000e+00 | 1.943e-04 |
| 4 | 4096 | 256 | 0.000e+00 | 4.856e-05 |
| 8 | 16384 | 256 | 0.000e+00 | 1.214e-05 |
| 16 | 65536 | 256 | 0.000e+00 | 3.035e-06 |
| 32 | 262144 | 256 | 0.000e+00 | 7.586e-07 |
| 64 | 1048576 | 256 | 0.000e+00 | 1.897e-07 |
| 100 | 2560000 | 256 | 0.000e+00 | 7.769e-08 |

**单调收敛**：epsilon_L2 从 7.78e-4（1:1）严格单调降到 7.77e-8（1:100），每档约 1/4——正是二阶中点积分的收敛率（源每细 2 倍，单元平均误差降 4 倍）。**守恒**：每档 epsilon_global = 0（精确到舍入）。

## ④ 结果图

- **场量云图**（`figures/field_map_contour.png`）：`2+sin(πx)·cos(πy)` 从 16×16 源映射到 64×64 目标，三面板（源 / 映射 / 映射−解析），映射与解析差全场 <1e-3。
- **跨尺度收敛曲线**（`figures/cross_scale_convergence.png`）：log-log 双轴，epsilon_L2（实线圆点）与 epsilon_global（虚线方点）随比例 1:1→1:100 单调下降，2% 判据线（红虚线）在图上显式标注。

## ⑤ 注意点（踩过的坑 / 局限 / 适用范围）

1. **纯 `sin(πx)·cos(πy)` 零总积分**：相对守恒误差无定义——这是本节点最大的坑。解法：守恒探针用 `2+sin·cos`（严格正），精度探针用纯 `sin·cos`，两者在报告里显式区分，不混用。
2. **1:100 稠密矩阵不可行**：`n_src×n_dst` 在 1:100 是 2.56M×256 ≈ 6.5 亿项（5 GB）。解法：可分离 box 快路径（两个 1-D 交叠），数学恒等（测试证明），不改变原语语义。
3. **`_uniform_mesh` 布局**：`CellSet.from_boxes` 是 x 慢变（row-major），可分离映射的 `reshape(n_x, n_y)` 必须与之对齐——测试里用 1:1/1:4 稠密 vs 可分离逐点验证锁死。
4. **适用范围**：本原语是**零领域语义**的（不认 DEM/RANS 是什么），只保证「守恒量在两种离散化之间精确重分配」。它**不**声称精度——精度由调用方对解析参考单独审计（`MapAudit.l2_vs_reference`）。DEM 颗粒场需先粗化为网格（本节点用 8×8 粗网格代表 DEM 分辨率），真正的颗粒→网格投影是后续节点。

## ⑥ 误差判定（关键量 vs 基准，逐项）

| 关键量 | 基准 | 实测 | 是否 <3% |
|---|---|---|---|
| C1 全局守恒误差（三模式） | 1% | 0（精确到舍入） | **是**（远小于） |
| C2 解析场 L2 误差 | 2% | 8.04e-4 | **是**（0.08%） |
| C3 恒等映射 epsilon_global | 1e-12 | 0 | **是** |
| C4 最细档 epsilon_L2 | 2% | 7.77e-8 | **是**（0.000008%） |
| C5 均匀场相对差 / 零场绝对差 | 1e-12 / 1e-15 | 0 / 0 | **是** |
| C6 DEM→RANS 动量守恒 | 1% | 1.85e-16 | **是**（远小于） |

**结论**：六判据全过，GAP-CROSS-MAP 从文档级闭合到实现级。无基准须声明的项：无（所有判据都有任务给定阈值）。

**审计链**：`results.json` 含 `git_commit`（40 位）、`generated_at`（UTC）、`numpy` 版本、每图 `sha256`；`verdict.json` 为机器可读 PASS/FAIL。所有数字从算子重算，零手抄。

**局限**：① 可分离快路径仅限 2-D 均匀 box 网格（非均匀/多边形走稠密算子）；② 1:100 的「源细于目标」方向是精度收敛方向，若反方向（目标细于源）则 L2 误差受源分辨率限制不收敛——这是保守映射的固有性质，报告已声明。
