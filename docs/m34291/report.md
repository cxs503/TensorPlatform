# 冷启动包保鲜机制成熟化：结构化条目账本 + 机器生成实时头（IN422-W4-N08 / m34291）

## 1 案例介绍（背景与参数）

冷启动包（AGENT_BOOTSTRAP.md）此前是**人工维护的 append-only 文本**：WORLD 行靠手改、
条目只增不失效、重复条目靠人眼发现，文档随时间静默腐化。本节点把冷启动包升级为
**结构化条目账本 + 机器生成的实时头**，在保留 append-only 审计价值的前提下允许条目
失效（stale）与合并（supersede）。

机制参数（全部机器可算）：

| 参数 | 取值 | 说明 |
|---|---|---|
| 条目 schema | `{{id, date, scope, trigger, text, refs, half_life_days, sup}}` | 结构化 JSON 条目 |
| 去重阈值 | 0.82 | 规范化后 SequenceMatcher ratio 聚类阈值 |
| 失效探针 | refs 存在性 + half_life 过期 | 每次运行重算，不落盘变更 |
| WORLD 行 | `WORLD: <ts>Z health=<status> src=GET /health` | 由 /health 实测时间合成 |
| 正文预算 | <= 90 行 | 溢出条目折叠为一行摘要 |
| 审计附录 | 每条目一行 `id sha256` | markdown 可反查 JSON |

验收判据：C1 去重召回 >= 0.9 且误合 <= 1 组；C2 三条故意引用不存在路径的条目全部标
stale；C3 WORLD 行时间与 /health 实测时间差 <= 60 s；C4 零领域语义（合成域名
Foobar/Quux）单测通过；C5 markdown 反查 JSON id 与 sha256。

## 2 怎么做的（方法与流程）

新模块 `tools/bootstrap_ledger/`（零领域语义，仅标准库）：

1. **entry.py**：条目模型 + 规范化 JSON 编码（sort_keys + 紧凑分隔符）+ sha256；
   账本文件 append-only（只增不改不删），失效/合并通过给旧成员写 `sup` 实现。
2. **dedup.py**：规范化（NFKC + 小写 + 非词字符转空格 + 空白折叠）→ 成对相似度
   （difflib.SequenceMatcher ratio）→ 贪心星型聚类（阈值 0.82，确定性：按账本顺序，
   与簇代表比较）。合并时簇内最新条目为 canonical，旧成员 `sup = canonical.id`。
3. **stale.py**：失效探针 = refs 在 root 下存在性检查（`missing_ref:<path>`）+
   账龄超过 half_life_days（`expired:<age>d>`）；stale 是**计算态**，每次重算。
4. **world.py**：`fetch_health` 返回 (payload, fetched_at)，fetched_at = 响应接收时刻
   （UTC）；`synthesize_world_line` 把该实测时间嵌入 WORLD 行，行格式固定可解析。
5. **render.py**：文档 = WORLD 行 + meta 行 + Body（活跃条目，新者在前，硬上限 90 行，
   溢出折叠一行）+ Audit 附录（全部条目逐行 `id sha256`，含 stale/superseded）。
6. **cli.py**：`build` 子命令串起 载入→聚类→(可选)合并→探针→WORLD 合成→渲染→报告 JSON。

测试 `tests/test_bootstrap_ledger.py`（10 用例）覆盖 C1–C5 + 预算 + 往返一致性；
C3 用本地临时 HTTP 服务实测 /health 语义，端到端 CLI 另对真实 :8010/health 跑通。

## 3 计算结果（数字全部由 results.json 程序化注入，零手抄）

| 判据 | 要求 | 实测 | 判定 |
|---|---|---|---|
| C1 去重召回 | >= 0.9 | 1.000（6/6 对命中） | PASS |
| C1 误合 | <= 1 组 | 0 组（8 簇 / 14 条目） | PASS |
| C2 失效检出 | 3/3 标 stale | 3/3（e-2026-12-01-004, e-2026-12-02-005, e-2026-12-03-006） | PASS |
| C3 WORLD 时差 | <= 60 s | 0.184 s（行: `WORLD: 2026-12-22 02:24:05Z health=healthy src=GET /health`） | PASS |
| C4 零领域语义 | 0 违例 | 0 违例（扫描 42 个禁词 × 7 个模块文件） | PASS |
| C5 审计反查 | 全条目 id+sha256 可反查 | 8/8 命中 | PASS |
| (e) 正文预算 | <= 90 行 | 90 行（200 活跃条目） | PASS |

**总体判定：PASS**（6/6 判据通过）。

## 4 结果图

- 图 1：14 条合成条目（8 唯一 + 6 扰动重复）的规范化相似度矩阵；红色虚线为 0.82
  阈值。真重复对 ratio >= 0.93，跨组最大 0.471，阈值两侧留足裕度。
- 图 2：(a) 正文行数随活跃条目数的增长曲线，90 行硬上限生效（200 条目 → 89 行 +
  1 行摘要 = 90）；(b) C2 演示账本中 3 条 ghost 引用全部被探针标 stale。

## 5 注意点（坑与局限）

1. **贪心星型聚类**：新条目只与簇代表比较，不做传递链式合并——避免长链误合，代价是
   极端情况下同一簇内离代表较远的成员可能漏聚（本账本规模下未出现）。
2. **C3 时差结构性偏小**：WORLD 行嵌入的是客户端接收时刻，时差主要来自时钟抖动；
   服务端时钟漂移不在本机制覆盖范围（需 NTP 层保证）。
3. **阈值 0.82 为战役判据固定值**：对更长/更短文本的普适性未做参数扫描（后续节点可做
   阈值-召回-误合的 Pareto 曲线）。
4. 演示账本为合成域名（Foobar/Quux），真实冷启动包迁移需另立节点做文本切分。
5. 相似度为 O(n^2) 成对计算，账本规模（百条级）内无压力；千条级需先做分桶。

## 6 误差判定

本节点为**平台机制任务，无物理量基准**（不涉及任何学科解算），故无「关键量 vs 基准
误差」意义上的误差项；判据均为阈值型，逐项对照见第 3 节表格，全部满足。最接近误差
语义的是 C1 召回裕度：实测 1.000 vs 要求 0.900，相对裕度 +11.1%（超出要求，非误差）；
C3 时差 0.184 s 相对 60 s 上限占用 0.31%。显式回答「是否 <3%」：C3 时差占上限比例
0.31% < 3%，是；其余判据为通过/计数型，不适用百分比误差表述（原因：无连续物理基准）。

## 7 审计链

- 模块：`tools/bootstrap_ledger/`（__init__/entry/dedup/stale/world/render/cli）
- 测试：`tests/test_bootstrap_ledger.py`（10 passed）
- 产物：`docs/m34291/`（ledger.json / ledger.md / ledger_report.json / results.json /
  verdict.json / fig1 / fig2）
- ledger.md sha256: `fa601668d9e06288ff4573c1ef696645224977c45cb4da1da16f58a74737456f`
- ledger.json sha256: `7f7d90e01f720d97ac317b8dbc7f37095342e13ced6c6131c4683ea666792c59`
- 复现：`python3 -m pytest tests/test_bootstrap_ledger.py -v`；
  `python3 -m tools.bootstrap_ledger.cli build --ledger docs/m34291/ledger.json --root . --out /tmp/l.md --report /tmp/r.json`
