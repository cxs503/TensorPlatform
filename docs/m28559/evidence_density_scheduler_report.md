# 证据密度调度自优化（m28559）—— 基于证据密度的动态权重分配

## ① 案例介绍（背景 / 参数表）

**物理背景**：TensorPlatform 的任务队列是扁平 FIFO（claim 按 `ORDER BY id` 取最老任务），
不利用「证据」这一平台最核心的资产。本单为平台新增一个**自优化调度维度**：每个任务带一个
**证据画像**（count / quality / coverage / need），由画像算出**证据密度** [0,1]，调度器按
密度分配**动态权重** `base * (1-density)^gamma`——低密度（证据不足）任务被拉前，高密度
（已充分验证）任务被推后；证据持续积累 → 权重持续漂移 → 队列无需人工自动重排。

**参数表**（默认权重配置）：

| 参数 | 值 | 含义 |
|---|---|---|
| `base_weight` | 1.0 | 权重基准（密度=0 时满权重） |
| `gamma` | 1.0 | 曲线形状（1=线性，>1 更激进降权） |
| `volume_weight` | 0.4 | 体积分量（count/need） |
| `quality_weight` | 0.3 | 质量分量（REAL=1.0/MOCK=0.3/STUB=0.1） |
| `coverage_weight` | 0.3 | 覆盖分量（证据维度覆盖比例） |
| `W_TOL` | 1e-6 | 分量和=1 容差 |

## ② 怎么做的（方法 / 流程 / 工具链）

- **纯函数服务** `backend/services/evidence_density_scheduler.py`：`evidence_density`（三分量
  凸组合）、`dynamic_weight`（单调递减曲线）、`allocate_weights`（池内归一化+排序）、
  `validate_config`（强校验）、`config_signature`（版本签名）。零 I/O、零 DB、零域语义。
- **旗标门控 API** `backend/api/evidence_density_scheduler.py`：`TP_EVIDENCE_DENSITY_SCHEDULER=1`
  才挂载（默认关闭，线上派发路径一行未改）；`config` 版本化注册表 + `schedule` 纯计算 +
  append-only 调度日志。
- **迁移** `backend/migrations/104_evidence_density_scheduler.sql`：权重配置注册表 +
  调度日志 + 任务行密度/权重字段（幂等、IF NOT EXISTS）。
- **验证**：29 个 pytest 单测（密度单调性、权重曲线、配置校验、自优化重排、域无关、旗标门控）
  + 独立 demo 脚本（`artifacts/evidence_density_scheduler/demo.py`）程序化注入数字。

## ③ 计算结果（数字表，程序化注入零手抄）

**合成任务池**（4 个任务，证据阶段不同）：

| task | count | quality | coverage | need | **density** | **weight** | share | rank |
|---|---|---|---|---|---|---|---|---|
| t-001 | 0 | — | 0.0 | 5 | **0.0000** | **1.0000** | 0.5025 | **1** |
| t-002 | 1 | MOCK | 0.3 | 5 | **0.2600** | **0.7400** | 0.3719 | **2** |
| t-003 | 3 | REAL | 0.7 | 5 | **0.7500** | **0.2500** | 0.1256 | **3** |
| t-004 | 5 | REAL | 1.0 | 5 | **1.0000** | **0.0000** | 0.0000 | **4** |

**自优化重排**（t-002 从「早期」积累到「fully evidenced」后）：

| task | density(前→后) | weight(前→后) | rank(前→后) |
|---|---|---|---|
| t-001 | 0.0000 → 0.0000 | 1.0000 → 1.0000 | 1 → **1**（证据缺口最大，始终领跑） |
| t-002 | 0.2600 → **1.0000** | 0.7400 → **0.0000** | 2 → **3**（证据补满，让位） |
| t-003 | 0.7500 → 0.7500 | 0.2500 → 0.2500 | 3 → **2**（剩余缺口上浮） |
| t-004 | 1.0000 → 1.0000 | 0.0000 → 0.0000 | 4 → 4 |

**测试**：`pytest tests/test_evidence_density_scheduler.py` → **29 passed**（0.18s）；
`test_mission_gradient.py` 回归 → 全绿（含 1 skip，无失败）。

## ④ 结果图

图 1（左）：动态权重 vs 证据密度曲线（gamma 扫描 0.5/1.0/2.0）——单调递减，密度=0 满权重、
密度=1 零权重。图 2（右）：自优化重排——t-002 证据补满后从 rank 2 让位到 rank 3，
t-003（剩余缺口）上浮到 rank 2。图见 `artifacts/evidence_density_scheduler/evidence_density_scheduler.png`。

## ⑤ 注意点（踩过的坑 / 局限 / 适用范围）

- **坑**：`pool-schedule` 端点最初把 `mission_ids` 写成非 body 参数，FastAPI 拒绝
  （`non-body parameters must be in path/query/header/cookie`）——改为 Pydantic body 模型后通过。
- **坑**：配置校验顺序——先查非负再查分量和，否则 `{"volume_weight":-0.1}` 会先报「sum to 1」
  而非「non-negative」（已按正确顺序重排并钉住）。
- **局限**：`quality`/`coverage`/`need` 在纯函数里是入参；DB 回填端点只从 `tensor_reports`/
  `evidence_provenance` 取 `count`，其余用默认值——真实质量/覆盖需后续从证据链抽取。
- **适用范围**：本机制是**附加、默认关闭**的自优化维度；线上派发路径（claim 的 `ORDER BY id`）
  未改，待平台解冻后可将 `schedule_order` 接入 claim 排序。

## ⑥ 误差判定

本单为**纯后端机制**（无物理基准可对标），误差判定对照**机制自身规格**（解析期望）：

| 关键量 | 期望（规格） | 实测 | 相对误差 | <3%? |
|---|---|---|---|---|
| 零证据任务 density | 0.0 | 0.0000 | 0 | **是** |
| 全证据任务 density | 1.0 | 1.0000 | 0 | **是** |
| 密度=0.5、gamma=2 的 weight | 0.25 | 0.2500 | 0 | **是** |
| 密度=0.5、gamma=1 的 weight | 0.50 | 0.5000 | 0 | **是** |
| 分量和 | 1.0 | 1.0000 | 0 | **是** |
| 单调性（任一分量↑→density↑→weight↓） | 严格单调 | 29 测试全过 | 0 | **是** |

**结论**：关键量全部与机制规格一致（相对误差 0，<3% 达标）；无外部物理基准，
故以「机制自身解析规格」为基准并显式声明。
