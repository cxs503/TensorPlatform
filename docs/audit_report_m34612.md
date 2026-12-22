# 战役节点终态语义与证据冗余审计报告 (m34612)
**审计时间**: 2026-12-22T21:34:35+00:00
**数据库路径**: /root/tp-agent/data/tp_agent.db

## 1. 审计概览
- 终态节点总数: 4
- 语义合规节点: 4
- 语义违规节点: 0
- 证据冗余条目: 1
- **终态分类准确率**: 100.00%
- **验收结论**: FAIL ✗

## 2. 节点明细
| node_id | campaign_id | status | semantic_valid | evidence_redundant | issues |
|---------|-------------|--------|----------------|--------------------|--------|
| n01 | p128w2b | completed | True | False | none |
| n02 | p128w2b | failed | True | True | none |
| n03 | p128w2b | skipped | True | False | none |
| n04 | p128w2b | completed | True | False | none |

## 3. 审计说明
本审计仅校验终态节点的结构完整性与证据唯一性，不涉船舶物理量。
语义合规判据：completed/skipped/blocked 需 result_summary；failed 需 fail_stage。
证据冗余判据：同一节点内 evidence.id 不得重复。