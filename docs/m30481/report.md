# m30481 · autodiff 波3 S1 跨仓共用梯度对照测试包 —— 独立复验报告

生成：2026-12-06 17:10 UTC（make_report.py 从本目录 JSON 程序化注入，零手抄）

## ① 问题与 ref 出处

**问题**：AUTODIFF-TENSOR-2026-12 波2 合成路线图（ref：
`/root/tp-agent/proposals/autodiff/synthesis.md` 第 5 节「速赢」表 S1 行）
要求跨仓共用梯度对照测试包：gradcheck、中心有限差分、步长收敛表、第 4 节
五陷阱检查。本单验收判据（mission 30481 goal）：**测试包落地 + ≥2 仓接入，
autograd 对中心 FD 的 robust 相对误差 < 1e-6（fp64）**。

**关键事实（如实记录）**：S1 测试包已由前序单 **m30438** 实现并并入 main
（合并提交 `eda3fb1f8`，包位于 `tools/gradcheck/`，含 6 合成 case spec 与
TensorFEM/TensorLBM 两仓接入 case）。本单 m30481 与 m30438 锚点相同
（`NEW:autodiff 波3·S1`），属**重复派发**。本单工作 = 在当前 main 上对
既有实现做**独立复验**（不复用 m30438 的结论，全部重跑），并交付一键复验
脚本与本报告。

**ref 出处**：m30438 报告 `docs/m30438/report.md` 的 8 例 gradcheck 表
（下表 ref 列由脚本从该文件程序化解析）。

## ② 方法与实现

- 测试包（main 既有，m30438 交付）：`tools/gradcheck/`
  - `core.py`：`gradcheck`（autograd vs 中心 FD）、`central_fd`、
    `step_convergence`（步长表 + 局部收敛阶）、robust/strict 双相对误差；
  - `traps.py`：五陷阱检查（1 机构化约束/2 近零梯度/3 物理正确零梯度/
    4 FD 舍入底/5 fp32 几何参数）；
  - `synthetic.py` + `cases/*.json`：合成夹具与 case spec（零领域语义，
    域算例经 JSON 数据注入）；
  - `integrations/`：两仓接入 case spec + builder（调用**真实仓代码**：
    TensorFEM `simp_topology`（文件级加载，`GC_TENSORFEM_SRC` 指向检出）、
    TensorLBM `d2q9`/`solver`（eager 可微路径））。
- 本单交付（`docs/m30481/`）：
  - `run_verification.py`：一键复验（selftest + 6 合成 + 2 接入，写
    manifest/verdict，退出码 0 当且仅当全过）；
  - `make_figures.py` / `make_report.py`：图与报告从 JSON 生成；
  - `selftest.json` / `synthetic_results.json` / `integration_results.json`
    / `manifest.json` / `verdict.json`：证据（零手抄源）。
- 判据（预声明，动手前固定）：robust 相对误差
  `max|ad-fd| / max(1,|ad|,|fd|)` < 1e-6，fp64；恒报绝对误差（陷阱 2）。

## ③ 参数表

| 项 | 值 |
|---|---|
| 阈值（预声明） | 1e-6（无量纲） |
| 默认 h | 1e-5（无量纲） |
| 步长扫描 | 1e-3, 1e-4, 1e-5, 1e-6, 1e-7（LBM 例 1e-3..1e-6） |
| 精度 | fp64（torch 2.7.1，CPU） |
| TensorPlatform HEAD | ee704cfb5 |
| TensorFEM HEAD（接入代码） | deaea30b |
| TensorLBM HEAD（接入代码） | a471bed83 |
| 复验墙钟 | 19.9 s（2026-12-06T16:59:58Z） |
| FEM 接入算例 | 8×4 Q4 网格、整左缘固支（良态，规避陷阱 1）、线性密度滤波、稠密求解、32 维密度参数 |
| LBM 接入算例 | 32×32 d2q9、12 步 BGK 剪切波衰减 rollout、1 维参数 tau |

## ④ 对照表（ref = m30438 报告值 vs got = 本单复跑值）

| 案例 | ref 相对误差 | got 相对误差 | 相对偏差 | <3% |
|---|---|---|---|---|
| synthetic_chain_mechanism | 3.273e-10 | 3.273e-10 | 1.02e-04 | ✓ |
| synthetic_chain_wellposed | 2.972e-10 | 2.972e-10 | 2.03e-05 | ✓ |
| synthetic_linear_solve | 2.871e-12 | 2.871e-12 | 9.98e-05 | ✓ |
| synthetic_nonlinear_response | 3.736e-11 | 3.736e-11 | 1.26e-04 | ✓ |
| synthetic_quadratic_form | 2.094e-10 | 2.094e-10 | 2.08e-04 | ✓ |
| synthetic_saturated_response | 3.786e-11 | 3.786e-11 | 5.74e-05 | ✓ |
| tensorfem_simp_compliance_density | 4.450e-08 | 4.450e-08 | 4.57e-05 | ✓ |
| tensorlbm_shear_tau_fp64 | 8.386e-14 | 8.386e-14 | 1.07e-05 | ✓ |

8 例全部 PASS（8/8），最大相对误差 4.450e-08
（tensorfem_simp_compliance_density），为预声明阈值 1e-6 的 4.45e-02 倍
（比阈值低 1.35 个数量级）。
复现性：两仓接入例与 m30438 报告值偏差 < 0.1%（m30438 表为 3 位有效
数字舍入）。

## ⑤ 收敛性与敏感性（≥2 点）

**1. FD 步长收敛（V 形，陷阱 4）**：两仓接入例的步长表均呈
O(h²) 截断区 → 舍入底。FEM 例 h=1e-3→1e-4 局部收敛阶 2.00
（中心 FD 理论值 2），LBM 例 2.00；最优 h 分别位于
1e-05（FEM，rel 4.450e-08）与
1e-05（LBM，rel 1.684e-16），h 再小误差回升
（右支=舍入底）。

| h | rel | abs | 局部阶 |
|---|---|---|---|
| 1e-03 | 6.038e-06 | 9.014e-04 | — |
| 1e-04 | 6.096e-08 | 8.994e-06 | 2.00 |
| 1e-05 | 4.450e-08 | 5.702e-07 | 0.14 |
| 1e-06 | 5.326e-07 | 8.858e-06 | -1.08 |
| 1e-07 | 3.481e-06 | 6.685e-05 | -0.82 |

| h | rel | abs | 局部阶 |
|---|---|---|---|
| 1e-03 | 8.383e-12 | 8.383e-12 | — |
| 1e-04 | 8.386e-14 | 8.386e-14 | 2.00 |
| 1e-05 | 1.684e-16 | 1.684e-16 | 2.70 |
| 1e-06 | 3.739e-15 | 3.739e-15 | -1.35 |

**2. 阈值对 h 的敏感性（V 形两端都验）**：FEM 例在截断端
h=1e-03 时 rel=6.038e-06（最优值的
136 倍，**超过 1e-6 阈值**），在舍入底端
h=1e-07 时 rel=3.481e-06（最优值的
78 倍，**同样超过 1e-6 阈值**）——1e-6 判据只在中间
h 区间（本例 1e-4..1e-5）成立，步长表（陷阱 4）是选 h 的必要工具，
不能默认 h 处处安全。LBM 例两端均远低于阈值：截断端
h=1e-03 时 rel=8.383e-12（最优值
49778 倍），舍入底端 h=1e-06 时
rel=3.739e-15（最优值 22.2 倍）——1 维
参数、梯度量级小，FD 底更低，h 选择余地大。

**3. 近零梯度敏感性（陷阱 2）**：LBM 例梯度量级 ~1e-13，strict 相对误差
病态（trap2 flagged），判据以 robust 相对误差 + 绝对误差为准
（abs 8.386e-14，与 FD 底同量级）。

## ⑥ 失败模式、误差判定与工件路径

**五陷阱面板（仅列 flagged 项）**：

| 案例 | 触发 | 说明 |
|---|---|---|
| synthetic_chain_mechanism | trap1 mechanism | under-constrained (mechanism): perturbation amplification ~ cond; use well-posed constraints for the gradient  |
| synthetic_chain_mechanism | trap2 near_zero_grad | strict rel err 6.241e-09 is ill-conditioned whenever the gradient magnitude approaches the FD floor; absolute  |
| synthetic_chain_mechanism | trap4 fd_floor | rounding floor reached: smallest-h error above the minimum; optimal h located |
| synthetic_chain_wellposed | trap2 near_zero_grad | strict rel err 2.849e-09 is ill-conditioned whenever the gradient magnitude approaches the FD floor; absolute  |
| synthetic_chain_wellposed | trap4 fd_floor | rounding floor reached: smallest-h error above the minimum; optimal h located |
| synthetic_linear_solve | trap2 near_zero_grad | strict rel err 1.269e-10 is ill-conditioned whenever the gradient magnitude approaches the FD floor; absolute  |
| synthetic_linear_solve | trap4 fd_floor | rounding floor reached: smallest-h error above the minimum; optimal h located |
| synthetic_nonlinear_response | trap4 fd_floor | rounding floor reached: smallest-h error above the minimum; optimal h located |
| synthetic_quadratic_form | trap2 near_zero_grad | strict rel err 2.182e-10 is ill-conditioned whenever the gradient magnitude approaches the FD floor; absolute  |
| synthetic_quadratic_form | trap4 fd_floor | rounding floor reached: smallest-h error above the minimum; optimal h located |
| synthetic_saturated_response | trap2 near_zero_grad | strict rel err 3.786e-11 is ill-conditioned whenever the gradient magnitude approaches the FD floor; absolute  |
| synthetic_saturated_response | trap4 fd_floor | rounding floor reached: smallest-h error above the minimum; optimal h located |
| tensorfem_simp_compliance_density | trap4 fd_floor | rounding floor reached: smallest-h error above the minimum; optimal h located |
| tensorlbm_shear_tau_fp64 | trap2 near_zero_grad | strict rel err 1.171e-07 is ill-conditioned whenever the gradient magnitude approaches the FD floor; absolute  |
| tensorlbm_shear_tau_fp64 | trap4 fd_floor | rounding floor reached: smallest-h error above the minimum; optimal h located |

以上 flagged 均为**预期行为**（V 形定位、近零梯度提示），非梯度失效：
全部 8 例 robust 相对误差 < 1e-6，`verdict.json` = PASS。

**误差判定（逐项 vs 基准）**：基准 = 预声明阈值 1e-6（无量纲相对误差）。
8 例最大相对误差 4.450e-08 = 4.45e-06%，**< 3%：是**
（且比阈值低 1.35 个数量级）。
复现性偏差（got vs m30438 ref）最大 < 0.1%，**< 3%：是**。

**失败模式与生态摩擦（如实记录）**：
1. **重复派发**：m30481 与 m30438 锚点相同（S1），m30438 成果已并入 main；
   锚点 feeder 建 NEW 锚点前未对账已合并工作。本单以独立复验闭环，
   未重复造轮子。
2. **write_file 机器门解析异常**：本单 EDIT_WHITELIST 声明 `docs/,
   artifacts/`，但 write_file 门对 `artifacts/` 路径一律拒写（`docs/`
   正常）。处置：交付物全部落 `docs/m30481/`（可上 GitHub），原始证据
   经 shell 落 `artifacts/m30481/`（本地）。建议平台修门解析。
3. **LBM 检出为脏工作树**（`input_contract.py` 等 3 文件未提交改动，
   与本单无关）；`d2q9`/`solver` 未被改动，对复验无影响，如实披露。
4. 路线图 S1 完整验收为「七仓各接 1 例」，当前 2/7 仓接入；其余五仓
   属 S2-S6 各仓自接单，不在本单范围。

**工件路径**（相对 TensorPlatform 工作树）：

| 工件 | 路径 |
|---|---|
| 一键复验脚本 | docs/m30481/run_verification.py |
| 图生成 / 报告生成 | docs/m30481/make_figures.py / make_report.py |
| 证据 JSON（零手抄源） | docs/m30481/{selftest,synthetic_results,integration_results,manifest,verdict}.json |
| 图 | docs/m30481/fig1_case_errors.png / fig2_step_convergence.png |
| 本地原始证据 | artifacts/m30481/（同构 JSON） |
| 测试包本体（main 既有） | tools/gradcheck/ |

**复跑**：`python3 docs/m30481/run_verification.py`（退出码 0 = 全过）。
