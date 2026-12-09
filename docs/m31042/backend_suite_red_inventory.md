# m31042 · backend suite 红测清单（main @ba5502ab）

## 方法

- 本机（loongarch64 worker）分 10 片跑 `pytest -q backend/tests/ --continue-on-collection-errors`（每片 <10min、1 核，符合本机短测试口径）；
- 红集与 `tools/ops/red_baseline.json`（374 条，2026-11-05 owner 批准）做集合差；
- 集群（loongarch64）无法跑该套件：cj9452 在 ~9% 处段错误（pandas 无 loongarch wheel，pip 源缺包）；CI 为 x86_64 ubuntu-latest。

## 口径声明（诚实边界）

- worker is loongarch64, CI is x86_64 ubuntu-latest: native-lib behavior may differ
- worker pydantic 2.13 / fastapi 0.136 vs CI pydantic 2.5 / fastapi 0.104: pydantic-model_rebuild artifacts possible
- worker lacks mlflow/celery/plotly/shap/onnx* (loongson mirror gaps): those tests classified env_missing, likely green in CI
- cluster (loongarch64) cannot run the suite: segfault at ~9% (cj9452), pandas wheel build fails

## 结论

- 基线红 374 条；本机当前红 367 条；
- **新增红（不在基线）103 条**，其中：
  - 环境假象 16 条 / 8 文件（本机缺 mlflow/shap/celery 或 pydantic 2.13 与 CI 2.5 差异；CI 大概率绿）；
  - **真实新增红 74 条 / 26 文件**（代码/测试失配、仓内模块缺失、仓内文件缺失——任何环境都红，即 CI ratchet 的 fresh 集主体）；
- 基线红本机已消失 110 条（CI 侧是否真绿待 CI 日志确认；ratchet 对缩小不敏感）。

## 环境假象文件（CI 大概率绿）

| 文件 | 原因 | 条数 |
|---|---|---|
| backend/tests/test_smoke.py | mlflow (client fixture -> main.app -> api.mlflow) | 8 |
| backend/tests/test_template.py | mlflow (client fixture) | 5 |
| backend/tests/test_abtest.py | mlflow (client fixture) | 2 |
| backend/tests/test_api.py | mlflow (client fixture) | 2 |
| backend/tests/test_auth_api.py | mlflow (client fixture) | 6 |
| backend/tests/test_research_factory.py | pydantic 2.13 model_rebuild (CI pins 2.5.0) | 2 |
| backend/tests/test_model_explain_shap.py | shap not on loongson mirror | 2 |
| backend/tests/test_experiment_observability.py | celery (installed late; recheck) | 2 |

## 真实新增红文件（需专项还债）

| 文件 | 条数 | 样例失败签名 |
|---|---|---|
| backend/tests/feat/test_benchmark_chain_m1388.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/feat/test_benchmark_integrity_audit.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/feat/test_resistance_kernel_unification.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_benchmark_audit_endpoint.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_benchmark_reference_integrity.py | 2 | honest-fail 语义断言失败（2 条，11-01 合入） |
| backend/tests/test_campaign_plans.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_campaign_routing_migration.py | 3 | 迁移升降级断言失败（3 条，11-09 合入） |
| backend/tests/test_capability_delta.py | 2 | 端点 404/回读断言失败（2 条，11-04 合入） |
| backend/tests/test_capability_semantics_api.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_coupling_contracts.py | 4 | registry 清洁性断言失败（4 条，11-09 合入） |
| backend/tests/test_delivery_semantics_eval.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_dtmb5415_benchmark.py | 3 | TypeError: holtrop_resistance() got an unexpected keyword argument 'ie_deg'（函数 11-03 后未加该参数，测试 11-29 合入即红） |
| backend/tests/test_inline_resistance_audit.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_issue27_register_422.py | 6 | 注册 422 校验断言失败（6 条，10-19 合入） |
| backend/tests/test_knowledge_sediment.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_missions_api_boundaries.py | 9 | 422/409 边界断言失败（9 条，11-09 合入） |
| backend/tests/test_new_modules.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_p92w3_n10_layering.py | 4 | 语料 sha 钉扎/判据断言失败（4 条，11-11 合入） |
| backend/tests/test_pipeline_orchestrator.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_property_registry.py | 4 | ModuleNotFoundError: services.property_registry.data_packets.ship_properties（模块从未入库，m9566 11-11 合入） |
| backend/tests/test_report_visibility_api.py | 12 | API 行为断言失败（12 条，11-11 合入） |
| backend/tests/test_resistance_benchmark_contract.py | 3 | 代理适用性披露断言失败（3 条，11-04 合入） |
| backend/tests/test_soul_wiring.py | 1 | 断言/导入失败（详见 JSON 清单） |
| backend/tests/test_status_contracts.py | 6 | 契约派生断言失败（6 条，11-07 合入） |
| backend/tests/test_taskplane_infra.py | 3 | compose/env 结构断言失败（3 条，11-07 合入） |
| backend/tests/test_worktree_governor.py | 1 | 断言/导入失败（详见 JSON 清单） |

## 处置建议

1. **专项还债战役**：26 文件 74 条真实新增红，逐文件修（代码或测试对齐），修一条缩一条（ratchet 只许缩）；
2. 或 **owner 批准重基线**：`red_ratchet.py measure-from-log --recompute --reason`（先例：2026-11-05 owner 批准 344→374）；
3. 机制补强：merge-master 流程未强制 backend suite ratchet 绿（红测试文件可被合入 main），建议加 PR 门禁或合流前 ratchet 检查。

## 机器可读版

`docs/m31042/backend_suite_red_inventory.json`（零手抄：由分片日志与基线 JSON 程序化生成）
