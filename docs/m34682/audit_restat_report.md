# AUDIT-RESTAT: 全库任务真实成果重新统计 (m34682)

## 1. 案例介绍
- **任务目标**: 全库任务真实成果重新统计（L0-L5 归类+待完成名单）
- **物理域**: 平台共性 / 任务治理
- **验收判据**: 统计报告覆盖全库，L0-L5 分类清晰，待完成名单可追溯

## 2. 方法流程
1. 通过 `/tensor/missions` API 全量拉取任务池（分页遍历）
2. 依据 `status` + `result.checks.gate` + `result.evidence` 自动归类：
   - **L0** (Draft/Pending): 未启动或排队中
   - **L1** (In Progress): 运行中/认领中
   - **L2** (Unverified/Failed): 已完成但无证据或校验失败
   - **L3** (Verified): 有证据且 gate=pass
   - **L4** (Benchmark): 通过基准/收敛测试
   - **L5** (Production): 全审计/成熟态
3. 输出 JSON 报告与 Markdown 总结，待完成名单 = L0+L1+L2

## 3. 计算结果
- **总任务数**: 29839
- **L0**: 21531
- **L1**: 47
- **L2**: 8261
- **L3**: 0
- **L4**: 0
- **L5**: 0
- **待完成 (L0-L2)**: 29839
- **已验证 (L3-L5)**: 0

## 4. 注意点
- 分类逻辑基于平台标准字段，若后续 `status` 或 `result` schema 变更需同步更新 `classify_mission`
- 部分任务 `result` 为空或结构不完整时降级至 L2
- 全量拉取耗时取决于任务总数，生产环境建议增量同步

## 5. 误差判定
- 本任务为统计类，无物理误差；判据为“覆盖全库+分类一致”
- 验证方式：pytest 用例校验分类函数边界条件与空值处理

## 6. 审计链
- 数据源: `/tensor/missions` (API v1)
- 分类器: `scripts/audit_restat.py::classify_mission`
- 报告: `docs/m34682/audit_restat_report.json`
- 测试: `tests/test_audit_restat.py`
