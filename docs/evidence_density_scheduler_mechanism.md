# 证据密度调度自优化机制（m28559）

## 1. 问题与动机

平台任务队列是扁平 FIFO（claim 按 `ORDER BY id` 取最老任务）。这没有利用
**证据**这一平台最核心的资产：一个任务/能力积累了多少证据（报告、基准、
溯源、验收），决定了它离「可接受」还有多远。本机制给调度加一个自优化维度：

- 每个任务带一个**证据画像**（count / quality / coverage / need）；
- 由画像算出**证据密度** [0,1]；
- 调度器按密度分配**动态权重** `base * (1-density)^gamma`：
  低密度（证据不足）任务被拉前（高权重），高密度（已充分验证）任务被推后（低权重）；
- 证据持续积累 → 权重持续漂移 → 队列**无需人工**自动重排（自优化闭环）。

## 2. 组件与边界

| 文件 | 职责 |
|---|---|
| `backend/services/evidence_density_scheduler.py` | **纯函数**：`evidence_density`（体积/质量/覆盖三分量凸组合）、`dynamic_weight`（单调递减曲线）、`allocate_weights`（池内归一化+排序）、`validate_config`（分量和=1 强校验）、`config_signature`（版本签名） |
| `backend/api/evidence_density_scheduler.py` | 旗标门控 API：`config`（版本化注册表）、`schedule`（纯计算+append-only 审计）、`pool-schedule`（DB 回填演示）、`self-declaration` |
| `backend/migrations/104_evidence_density_scheduler.sql` | `evidence_density_config`（权重配置注册表）+ `evidence_density_schedule_log`（append-only 调度日志）+ 任务行密度/权重字段 |
| `backend/tests/test_evidence_density_scheduler.py` | 29 个单测：密度单调性、权重曲线、配置校验、自优化重排、域无关、旗标门控 |

## 3. 公式

```
density = (w_v * min(count/need,1) + w_q * quality + w_c * coverage) / (w_v+w_q+w_c)
weight  = base * (1 - density)^gamma
```

- `quality` 取证据分级：REAL=1.0 / MOCK=0.3 / STUB=0.1；
- `gamma=1` 线性，`gamma>1` 对高密度任务更激进地降权；
- 默认配置 `{base:1.0, gamma:1.0, v:0.4, q:0.3, c:0.3}`。

## 4. 自优化性质（测试钉住）

- **单调**：任一分量增长 → 密度增长 → 权重下降；
- **确定性**：同池同配置 → 同序（tie-break 按 task_id）；
- **重排**：任务证据积累后，其权重下降、证据缺口更大的同伴上浮；
- **全满池**：全部 fully-evidenced → 权重全 0、顺序稳定（不空转）。

## 5. 集成与安全

- 默认关闭（`TP_EVIDENCE_DENSITY_SCHEDULER=1` 才挂载），线上派发路径一行未改；
- 零域语义：无任何租户域词条进代码（机器检查钉住）；
- 调度日志 append-only：已算调度不可覆盖（自优化审计）。
