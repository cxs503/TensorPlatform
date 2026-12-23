# 冷启动包三方一致性：WORLD 行 × dispatcher 心跳 × 战役实时态的漂移检测与陷阱条目降级审计

**节点**: P34153W3-N06 · **任务**: m34687 · **仓**: TensorPlatform · **分支**: agent/m34687
**基线**: main (db80947ca) · **prereg**: `prereg/p34153w3_n06_prereg.json`（实现前冻结，commit cf293df69）
**审计工件**: `runs/m34687/audit_real.json`（sha256 `d9aeed8af77fdcf6ff59deed877c7d454bfbdf82269c9e180cc69122ae17989b`）

---

## ① 案例介绍（背景与参数）

冷启动包（`AGENT_BOOTSTRAP.md`）头部有一行机器可读的世界断言（WORLD 行），例如
`WORLD: 2026-12-23 02:49:58 dispatcher 心跳正常（战役/池实时态查 campaign_plans/nodes 表）`。
该行由人/守护进程手写或机器合成，**会静默过期**：行内声称的"心跳正常"与数据库实时态之间
没有任何机制化的对账。本节点建立**三方一致性三角**，让每一句世界断言都带可复算的时效证据，
并让过期断言自动降级；同时对 KNOWN_TRAPS 账本做**有效性降级审计**（探测通过 → VALID→STALE，
只降权不删除，保持 append-only）。

| 参数 | 值 | 来源 |
|---|---|---|
| R1 阈值 | \|WORLD ts − DB 心跳\| > 24 h 判漂移 | prereg 冻结 |
| R2a 阈值 | 声称 running_nodes=N 与实时 in-flight 数精确相等 | prereg 冻结 |
| R2b 阈值 | 声称 dispatcher 存活 且 DB 心跳龄 > 15 min 判漂移 | prereg 冻结 |
| R3 阈值 | health 广告 sha256 与台账文件实算 sha256 精确相等 | prereg 冻结 |
| 探针 | P1 WORLD 行解析 / P2 GET /health / P3 战役聚合（只读 GET） | 实现路径 (1) |
| 陷阱探测类型 | endpoint_exists / file_exists / file_absent / command_ok / pattern_absent | 实现路径 (3) |

## ② 怎么做的（方法与流程）

1. **prereg 先行**（判据 e）：阈值、判据数字、停止规则在实现前写入
   `prereg/p34153w3_n06_prereg.json` 并单独 commit，实现与验收运行只读该文件。
2. **新模块** `tools/bootstrap_consistency/`（6 文件，零领域语义）：
   - `worldline.py`：WORLD 行解析（兼容手写旧格式与 `bootstrap_ledger` 机器格式），
     抽取机器可读断言（`health=<s>`、`heartbeat ok`/`心跳正常`、`running_nodes=<n>`、`active_plans=<n>`）；
   - `probes.py`：P2 health 探针、P3 战役聚合探针（`/public/overview` + 活跃 plan + 逐 plan 节点，
     全部 GET；DB 心跳 = 活跃 plan/节点 updated_at 与运行中 mission heartbeat_at 的最大值）、
     台账 sha256 实算；
   - `triangulate.py`：纯函数三角规则 R1/R2a/R2b/R3（无 I/O，阈值注入）；
   - `trap_audit.py`：陷阱条目解析（KNOWN_TRAPS 节内 `- YYYY-MM-DD text` 子弹），
     探测注册表按 `sha256(date|text)[:12]` 键控；探测通过 → STALE，失败 → VALID，未注册 → PROBE_MISSING；
   - `audit.py`：CLI 编排，**全流程只读**（对 bootstrap/台账/数据库只读，唯一写=自身工件），
     输出 JSON 审计工件 + 人类可读 diff 建议（建议只，不改 bootstrap）。
3. **与既有模块的边界**：`tools/bootstrap_ledger/`（m34291）负责 WORLD 行**合成**与条目 ref 探测；
   本模块负责**跨源对账**与陷阱降级，不重复其功能。
4. **合成夹具**（`tests/fixtures/bootstrap_consistency/`，全合成名 Foobar/Quux）：
   合成 bootstrap（WORLD 行 + 5 条陷阱）、合成 health（内嵌合成台账 sha256）、合成 DB 态、
   探测注册表（2 过 3 败）。
5. **验收运行**：pytest 19 用例（判据 a/c/d + CLI 端到端）；真实运行对
   `/root/tp-agent/AGENT_BOOTSTRAP.md` + 活体平台执行一次（判据 b）。

## ③ 计算结果（数字全部由 JSON 工件程序化注入，零手抄）

| 判据 | 要求 | 实测 | 判定 |
|---|---|---|---|
| (a) 注入实验 recall | 3/3 | 3/3（R1/R2a/R3 各 1 条，无多余） | PASS |
| (a) false-positive | 0 | 0（基线 0 条；每次单注入恰 1 条） | PASS |
| (b) 真实运行漂移清单 | 允许空，须留工件 sha256 | **1 条漂移**（R1，见下）；工件 sha256 `d9aeed8a…989b` | PASS（非空，如实报告） |
| (c) 陷阱审计器 | 5/5 | 5/5（2 STALE + 3 VALID 全对） | PASS |
| (d) 零领域语义 | 0 命中 | 0 命中（`domain_leak_scan.py` 扫模块+测试+夹具，rc=0） | PASS |
| (e) prereg 冻结 | 实现前 | commit cf293df69 先于实现 commit | PASS |
| pytest | 全绿 | 19 passed | PASS |

**真实运行（b）明细**（`runs/m34687/audit_real.json`）：

| 量 | 值 |
|---|---|
| WORLD 行 | `WORLD: 2026-12-23 02:49:58 dispatcher 心跳正常（…）`（第 3 行） |
| 断言抽取 | dispatcher_alive=true；running_nodes/active_plans 无数值断言 |
| health | status=healthy, version=2.2.0 |
| R3 台账 | 广告 sha256 = 实算 sha256 = `618d37ff…8ac89`（一致） |
| 战役实时态 | active_plans=100（API 上限 100，**下界**）、in-flight 节点=129、运行中 mission=47 |
| DB 心跳 | `2027-02-08T18:53:57.853490+00:00`（**未来时间戳**） |
| 漂移 | R1：\|WORLD ts − DB 心跳\| = **1144.07 h** > 24 h |
| 陷阱 | 16 条，全部 PROBE_MISSING（未注册探测=审计缺口，不降级） |

**漂移根因定位**（只读 API 复算）：plan 9289 的 6 个节点（id 901279–901284）
`updated_at` 为 2026-12-25 … 2027-02-08 的未来值，且时刻同为 18:53:57.853490
（批量写入把计划日期戳进了 updated_at）。DB 心跳代理取最大值，被未来行污染 → R1 触发。
这是本审计设计要抓的**真实漂移**，honest 报告，不粉饰。

**真实运行 attempt 1**（`runs/m34687/audit_real_attempt1_401.json`）：共享临时 token 文件被
其他智能体覆盖（正是 bootstrap 陷阱 2026-11-07 条所述现象）→ plans 探针 401 → 输入错误运行，
**不作为验收运行**；换新 token 独占文件名后重跑为验收运行（阈值未动，非改判据重跑）。

## ④ 结果图

- 图 1 `fig1_triangle.png`：一致性三角（三探针 × 三规则）+ 陷阱降级通道。
- 图 2 `fig2_drift_timeline.png`：R1 漂移时间线（WORLD ts / 审计时刻 / DB 心跳，1144 h 缺口 vs 24 h 阈值带）+ 根因注记。
- 图 3 `fig3_trap_audit.png`：合成陷阱审计 5/5（2 STALE/3 VALID）与真实 bootstrap 16 条 PROBE_MISSING。
- 图 4 `fig4_injection_matrix.png`：注入实验矩阵（recall 3/3、FP 0）与真实运行两次尝试。

## ⑤ 注意点（坑 / 局限 / 适用范围）

1. **共享临时文件名陷阱再次应验**：`/tmp/tok.txt` 被并发智能体覆盖导致 attempt 1 的 401；
   正解=独占文件名（`/tmp/m34687_tok2.txt`）。该条与 bootstrap 既有陷阱同源，建议注册
   `pattern_absent` 探测（`post_report_*.py` 中不再出现共享名）作为其消解探测。
2. **DB 心跳代理的已知弱点**：取 max(updated_at) 会被未来日期行污染（本次即因此报出真实漂移）。
   改进方向：对 `updated_at > now()` 的行单独计数并降级为"数据质量告警"而非心跳源（后续节点）。
3. **plans API 上限 100**：active_plans=100 是下界（`plans_capped=true` 已入工件）；
   running_nodes=129 同为下界。R2a 精确匹配在封顶时可能漏报，已在 prereg 声明。
4. **旧格式 WORLD 行无时区标记**：按 UTC 解释（24 h 阈值可吸收 ±8 h 时区歧义，prereg 已声明）。
5. **适用范围**：本机制对任意含 WORLD 行 + KNOWN_TRAPS 节的冷启动文档适用；
   探测注册表为空时陷阱审计只报 PROBE_MISSING 缺口，不做任何降级（保守）。
6. 真实 bootstrap 在仓外（`/root/tp-agent/`），审计以路径参数注入，**从不写回**。

## ⑥ 误差判定

本节点是**平台语义的一致性审计机制**，不是求解器验证，**无物理基准值**（声明原因：
判据为精确计数/精确匹配，不存在"相对误差 <3%"意义上的基准）。逐项对照：

| 关键量 | 基准（prereg 冻结） | 实测 | 是否达标 |
|---|---|---|---|
| 注入 recall | 3/3 | 3/3 | 是（100%） |
| false-positive | 0 | 0 | 是 |
| 陷阱判定 | 5/5 | 5/5 | 是（100%） |
| 域词命中 | 0 | 0 | 是 |
| R1 缺口（真实运行） | ≤24 h | 1144.07 h | **漂移成立**（机制正确触发，非测量误差） |

**结论**：判据 (a)–(e) 全部 PASS；真实运行报出 1 条真实漂移（R1，根因=plan 9289 未来日期行），
漂移清单非空且已留工件 sha256；陷阱账本 16 条全部 PROBE_MISSING（审计缺口，建议后续节点补注册探测）。
