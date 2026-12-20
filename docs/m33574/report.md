# m33574 · TensorPlatform main CI 修复报告

## 1. 案例介绍

本单针对 `TensorPlatform` main `c4047c1ab480` 的 CI 红测。失败面分为两类：contract 门（结构域面清单内容漂移）与 backend suite（相对 374 条历史红基线产生新增红）。目标是消除新增红，使 PR 正常门禁可通过；不改变历史 honest-FAIL 基线。

本任务不涉及船舶几何、物理场或数值格式，因此没有场量云图或物理解误差曲线；结果图以可机器复核的测试/门禁表格呈现。

## 2. 方法

1. 从 main 切出 `agent/m33574`，先复现 contract pytest、结构域面门与台账 pin 门。
2. 将 backend suite 分为 8 个本地短批次，与 `tools/ops/red_baseline.json` 做集合差，得到修复前 43 条新增红。
3. 按根因修复：恢复遗漏的耦合契约与 DTMB-5415 Holtrop 修正；纠正阻力 API 的摩擦/形状项分解；修复 SQLite 启动迁移与健康检查；补齐 mission 契约测试夹具；将冻结证据从运行时 `artifacts/`、`runs/` 迁入 `docs/` 并保留来源。
4. 对修改面运行定向回归，重跑 contract 门与结构/台账门。

## 3. 计算结果

| 检查 | 通过 | 失败/返回码 | 最终状态 |
|---|---:|---:|---:|
| contract_pytest | 30 | 0 | 0 |
| targeted_regression_group_1 | 226 | 0 | 0 |
| targeted_regression_group_2 | 145 | 0 | 0 |
| domain_surface_gate | — | 0 | 0 |
| ledger_contract_gate | — | 0 | 0 |

- backend 历史红基线：374 条。
- 本地分批扫描新增红：修复前 43 条；代码与夹具修复后 14 条；逐条复验后剩余 5 条环境差异。
- 剩余 5 条均为本沙箱依赖差异，而非 CI 固定环境差异：

- `backend/tests/test_issue27_register_422.py::TestRegisterValidation422::test_valid_register_not_500`
- `backend/tests/test_model_explain_shap.py::ModelExplainShapTest::test_bare_tree_model_keeps_tree_explainer`
- `backend/tests/test_model_explain_shap.py::ModelExplainShapTest::test_non_tree_wrapper_uses_model_agnostic_shap`
- `backend/tests/test_new_modules.py::test_organizations_require_authentication`
- `backend/tests/test_new_modules.py::test_viewer_cannot_create_organization`

## 4. 结果图

无图。理由：本单是平台契约/后端 CI 修复，没有空间场、网格或物理收敛序列；上表与 `verification.json` 是更合适的可复核结果载体。

## 5. 注意点

- 未删除或覆盖历史红基线；honest-FAIL 仍保留。
- 冻结证据迁入 `docs/` 时仅重定位并脱敏本地绝对路径，指标、语料哈希与标签未改。
- 本沙箱为 loongarch64，缺少 CI 固定的部分二进制 wheel；集群复现亦受架构限制。远端 GitHub Actions 结果需由正常 PR 门禁最终确认。
- 结构域面清单的两次重签均使用 owner mission `m33574` 授权，未增加模块或依赖。

## 6. 误差判定

- 物理量 vs 基准误差：**不适用**。本单无物理计算基准，不能给出 `<3%` 的物理误差结论。
- CI 判据：contract pytest 30/30、定向回归 371/371、结构域面门与台账 pin 门均通过；本地新增红从 43 降至 14，逐条复验后剩余 5 条已说明的沙箱依赖差异。
- 是否 `<3%`：**不适用（无物理基准）**；是否可合并：**待远端 CI 门禁最终裁决**。
