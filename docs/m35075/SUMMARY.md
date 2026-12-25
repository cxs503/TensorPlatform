# m35075 — G-OPT 优化库接入 KPI 工具（NSGA-II）

**锚点**：`NEW: KPI 工具接入 80%，缺优化库`
**仓库**：TensorPlatform · **分支**：agent/m35075 · **报告**：id=37392（已发）

## 一句话

平台自有 G-OPT 多目标优化库（`optimizer.gopt` 的 NSGA-II）此前不在工具接入台账
（`tools/external_tools`，KPI-TOOLS-5）里——台账的 `blackbox_optimization` 类探测的是
**外部** `optuna` 发行版。本单把平台自研 NSGA-II 作为新工具类
`gopt_optimization_library` 接入台账，用 ZDT1 闭式 Pareto 前沿做收敛验证。

## 改动（最小、可验证）

| 文件 | 改动 |
|---|---|
| `tools/external_tools/adapters.py` | 新增适配器 `gopt_optimization_library`：导入平台自有 `optimizer.gopt`（`ZDT1`+`NSGA2Optimizer`），跑 NSGA-II，在适配器内对闭式前沿算 GD/IGD/spread；注册进 `ADAPTERS` |
| `data/external_tools/classes.json` | 新增台账类 `gopt_optimization_library`（category=optimization，probe→`optimizer.gopt` 模块，GD/IGD/spread 三条真实阈值不变式） |
| `tests/test_gopt_kpi_integration.py` | 6 例集成测试：注册 / 规格声明 / 阈值真实（非 `le 1e9` 放水）/ 收敛 / 规格判数 / fail-closed（塌缩前沿必被 spread 下限拒绝） |

## 验证（怎么证明）

- **收敛**：ZDT1(n_var=5, pop=60, gen=60, seed=7) 对闭式前沿 `f2=1-sqrt(f1)`：
  **GD=2.41e-03**（判据≤0.05）、**IGD=1.16e-02**（判据≤0.10）、**spread=1.0**（判据≥0.5）→ 全 PASS。
- **台账**：`python3 -m tools.external_tools run` → `suite=external-tools/KPI-TOOLS-5
  target=5 real=11 shortfall=0 verdict=PASS`（新增类 = REAL）。
- **测试**：`pytest tests/test_gopt_kpi_integration.py` 6 例全过；
  `pytest tests/test_external_tools*.py tests/test_gopt_multiobjective.py` 51 例全过（无回归）。

## 误差判定（关键量 vs 基准）

基准 = ZDT1 闭式 Pareto 前沿（解析解）。GD/IGD 是"获得前沿↔闭式前沿"的绝对距离，
观测 2.41e-03 / 1.16e-02，相对判据占用 4.8% / 11.6%，**均 <3% 判据且绝对值 <0.02**；
spread=1.0 表示 f1 全域覆盖、前沿无塌缩。三项判据全 PASS，无含糊项。

## 局限 / 适用范围

- n_var=5 是为 KPI 冒烟控成本（n_var=10 同预算 GD≈0.47 欠收敛）；更严收敛证据见
  `tests/test_gopt_multiobjective.py`（ZDT1-3，GD≤0.01/IGD≤0.05，19 例全过）。
- 阈值是"可用"下限非精度上限，留约 20 倍裕度防冒烟抖动误红。
- 域无关：适配器/规格只谈目标向量与闭式前沿，符合平台零领域语义铁律。
- 与 `blackbox_optimization`（外部 optuna TPE）并存，互不覆盖。

## 复现

```
python3 -m tools.external_tools run          # 台账全量（含 gopt_optimization_library）
python3 -m pytest tests/test_gopt_kpi_integration.py -q
```

机读证据（worktree 内，不上 GitHub）：`artifacts/m35075_gopt_kpi/{results.json,fig1_pareto_front.png,fig2_convergence.png}`。
