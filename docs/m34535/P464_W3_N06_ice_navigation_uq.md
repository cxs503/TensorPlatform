# P464-W3-N06 · 冰区航行不确定性量化验证面（m34535）

## 交付物

| 路径 | 内容 |
|------|------|
| `backend/services/pce_uq/marginals.py` | **新增 `beta` 边际族**：`Beta(a,b)` 经等概率映射 `z=2F(x)−1` 并入 Legendre 基（`basis_family='legendre'`），逆 CDF 采样 / 标准映射 / 逆映射 / 闭式矩 |
| `backend/services/ice_navigation_uq.py` | **冰区航行 UQ 框架**：全模型 `R_ice(h,C)=C·R_level(h)+(1−C)·R_open`、order-3 Legendre PCE（回归+LOO）、闭式 Sobol'、Saltelli MC 参考、负控、验证管线 |
| `tests/test_ice_navigation_uq_p464.py` | **23 项 pytest**（Beta 边际 / 全模型 / PCE 代理 / Sobol' / 负控 / 验证管线），全绿 |
| `tools/ice_navigation_uq_benchmark.py` | 工件一键复现（JSON + 图） |
| `artifacts/p464_w3_n06/` | `pce_coefficients.json`、`sobol_sensitivity.json`、`validation_report.json`、`sensitivity_bar.png`、`response_surface_contour.png` |
| `post_report_m34535.py` | 论文级报告发布（已发，id=36440） |

## 验收判据（全部机器裁决）

| 判据 | 数值 | 阈值 | 结果 |
|------|------|------|------|
| c1 · 留一法交叉验证 | 2.89% | < 5% | PASS |
| c2 · 代理 NRMSE（N=1000） | 4.03% | < 5% | PASS |
| c3 · Sobol' vs MC（N=10⁴） | 最大 8.20% | < 10% | PASS |
| c4 · `S_h+S_C+S_hC` | 1.0000 | ≈ 1 | PASS |
| c5 · 负控（C 固定） | `S_C=0, S_h=1` | — | PASS |

## 关键数字（程序化注入，零手抄）

- **PCE 代理**：`S_h=0.526`、`S_C=0.366`、`S_T,h=0.634`、`S_T,C=0.474`、`S_hC=0.108`。
- **MC 参考**（Saltelli，N=10⁴）：`S_h=0.527`、`S_C=0.399`、`S_T,h=0.639`、`S_T,C=0.475`。
- **负控**：`C=0.5` 固定 → `S_h=1.0`（1-D PCE，方差全归 h）。

## 审计链

- 所有数字源自 `artifacts/p464_w3_n06/validation_report.json`（`run_validation()` 确定性输出）。
- 报告 JSON 内 `criteria` 为机器裁决（`pass` 布尔）。
- 测试 `tests/test_ice_navigation_uq_p464.py` 独立复算（不读回被测代码输出）。

## 局限

- 本节点验证 **PCE 代理对全模型的逼近能力**（UQ 框架正确性），非 Lindqvist 模型对实船阻力的绝对精度（后者 `docs/m1720` 已判 WITHHELD）。
- `R_open` 为常数（15% × 平均冰厚处 `R_level`）；敞水阻力随航速显著变化时需纳入第三随机输入。
- 阶数 `p=3` 对 `R_level(h)` 的 `h^1.25` 弯曲项有截断（LOO 2.9% 已量化）。
