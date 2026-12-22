# capability_cascade —— 跨仓能力依赖图与验证级联 (P336W3-N04)

12 仓租户制下, 上游能力变更 (commit / 成熟度裁决) 自动触发下游依赖能力
重验证的机器机制。交付四件套:

| 模块 | 职责 |
|---|---|
| graph.py | 从 feature_ledger 数据驱动提取 capability_slug 依赖边 (R1 词边界引用规则, 跨仓), Kahn 拓扑排序 / 无环校验 / 确定性破环 |
| cascade.py | 级联引擎: TriggerEvent -> 下游传递闭包 -> VerifyTask (纯函数, task_key 幂等) |
| queue.py | cascade_verification_queue 队列: 依赖序 (depth, priority) 出队, cluster 作业规格 (默认 dry-run) |
| contract.py | 契约注入: 未合并分支节点目标文本强制标注「基线=main，上游未合并」+ 上游接口契约块 |
| watcher.py | 事件轮询: cascade_trigger_events + tensor_maturity_verdicts |
| store.py | DSN 解析 (只认 postgresql*) + 幂等 DDL |

迁移: backend/migrations/134_capability_cascade.sql (三表)。
测试: backend/tests/test_capability_cascade.py (17 用例)。
判据: C1 跨仓边>=20 · C2 级联延迟<=60s · C3 DAG 无环 · C4 标注 100%。

CLI (cd backend):

    python -m services.capability_cascade build-graph --out <dir> [--persist]
    python -m services.capability_cascade cascade --repo <repo> --ref <sha> --out <dir>
    python -m services.capability_cascade inject --capability <slug> --goal <text> --statuses <json> --out <dir>
    python -m services.capability_cascade report --out <dir>
