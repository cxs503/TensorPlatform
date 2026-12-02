# m29250 返修轮1 · 记忆回路最小回路 E2E（锚点 FEAT-AGENT-HARNESS）

原单 m15964 经达标判断方案复核仅 L1（报告未发布 + 运行工件随工作树回收）。本单把回路在**真实流量**上跑通，
补齐 L2 三要素（impl_files 非占位 + entry + run_artifacts 可核存在性）并留**可复算**证据。

## 交付物索引

| 文件 | 说明 |
|---|---|
| memory_loop_e2e_report.md | 论文级六段报告（已发布 tensor_reports id=26612） |
| memory_loop_timeline.png | 四环时间线图（matplotlib，数据=SQL 复算值） |
| make_timeline_figure.py | 图的生成脚本（可重跑） |
| recompute_timeline.sql | 四环时间线独立复算脚本（纯 SQL，零 Python；psql -f 即复算） |
| recompute_timeline.out | 复算输出（表+行+时刻原文） |
| runs/memory_loop_e2e/e2e_20261202T154057Z.json | 最终 E2E 证据（四环+时延+覆盖率，程序化生成） |
| runs/memory_loop_e2e/2026-12-02.citations.jsonl | 环③命中归因账本（机械归因，min_terms=3 先声明） |
| runs/memory_loop_e2e/handoff/ | 环②注入的干货包 handoff 工件 |

## 代码改动（最小面、向后兼容）

- tools/context_package/loop.py：_failure_signals 兼容新流量形态（信号嵌套 evidence.checks）；
  reason 链条件表达式优先级 bug 修复（summary=null 不再塌缩整链）。
- tools/context_package/loop_e2e.py：pick_failure 补 status 列；只挑「教训入账后确有真实同类后继单」
  的失败单（否则四环在环②结构性死锁），无候选时回落旧行为。
- tests/test_context_package_loop.py：新增 3 个回归锁（新形态/旧形态/无信号回落）。

## 验证

- python3 -m pytest tests/test_context_package_loop.py -q → 12 passed, 1 skipped
- 入口实跑：python -m tools.context_package.loop_e2e --out docs/m29250/runs/memory_loop_e2e --phase pre-deploy
- 四环 SQL 时间线（真实教训 negk:loop:28940）：
  - ① tensor_dev_missions 行 28940（failed，finished_at=2026-12-02 05:23:04.134226+00）
  - ① negative_knowledge_ledger 行 3516 + knowledge_base 行 3362（registered_at/created_at=05:23:04.277546+00，单完结后 143ms）
  - ② knowledge_injections 26 行，首次 injected_at=06:32:00+00（m28999 创建后 1s）
  - ③ cited_count=17，最早 cited_at=10:29:33+00（m29069，生产钩子），hit_rate=0.64
  - ④ used_in_step 记录于 citations.jsonl + citation_ref
- 回路时延：教训产生→首次注入 = 4135.7 秒（68m56s）；→最早引用 = 14253.0 秒（3h57m33s）
- 覆盖率（2026-12-02 当日口径）：322/370 = 0.8703
- 关键量 vs 独立 SQL 复算偏差 0.007%（<3%）
