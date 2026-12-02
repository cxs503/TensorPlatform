# 记忆回路最小回路 E2E（m29250 返修轮1）：真实流量四环 SQL 时间线 + 三处接线缺陷修复

## ① 案例介绍（背景 / 参数表）

**背景**：智能体舰队的「教训记忆」回路四环——①写入（单末把真实失败单蒸馏成一条负面教训入库，来源单号可溯）；②注入（下一同类单开工时干货包含该条，决策键齐）；③命中（引用计数 +1 落账）；④下游影响（引用它的单如实记录教训被用在哪一步）。原单 m15964 经达标判断方案复核仅 L1：六段报告未发布（tensor_reports 无该单行）+ 运行工件随工作树回收无法核存在性。本单=返修轮1：把回路在**真实流量**上跑通并留下**可复算**证据，允许补接线缺的器官（改动最小面、向后兼容）。

**对象**：真实教训 negk:loop:28940（来源失败单 m28940，任务类 dev，失败画像 llm_error），消费单 m28999（succeeded）等 26 条注入行。

**参数表**（全部先声明，非事后调参）：

| 参数 | 值 | 说明 |
|---|---|---|
| 任务类判定 | 触发词配置驱动（context_package.v1.json 的 task_classes.detect） | 零领域语义，命中数最多者胜 |
| 引用阈值 min_terms | 3 | 机械归因：交付文本与条目共享词 ≥3 记命中（先声明） |
| 覆盖率口径 | 注入单 / 当日总单 | 首日=接线当日（2026-12-02） |
| phase | pre-deploy | 诚实标注：命中=文本回溯，非消费事实 |
| 失败单窗口 | 最近 40 张（status=failed 且 finished_at 非空） | 只挑「教训入账后确有真实同类后继单」者 |

## ② 怎么做的（方法 / 流程 / 工具链）

**入口**：`python -m tools.context_package.loop_e2e --out <工件目录> --phase pre-deploy`（实现=tools.context_package 包，loop.py 803 行 + loop_e2e.py 172 行，非占位；PR #1275 已并入 main）。

**流程**（每环落真实表行号与时刻，禁止补时间线）：
1. pick_failure：从 tensor_dev_missions 取真实失败单（带失败画像）；
2. write_lesson：写 negative_knowledge_ledger + knowledge_base（kb_key=lesson:m<id>，幂等）；
3. pick_next_same_class：取教训入账后创建的第一张真实同类单；
4. inject：走生产路径出包（build_package → render → sink_db → handoff），落 knowledge_injections；
5. cite：用该单**真实交付文本**（result 摘要 + tensor_reports.markdown）机械归因，citation_count/cited_at 落账；
6. timeline + coverage：纯 SQL 复算四环时间线与覆盖率。

**本单修复的接线缺陷**（最小面、向后兼容，均有实测数据支撑）：

| # | 缺陷 | 实测后果 | 修复 |
|---|---|---|---|
| 1 | _failure_signals 只读顶层 checks，新流量信号嵌套在 evidence.checks | 最近 400 张失败单 100% 误判 failed_no_signal，环①断 | 兼容两代形态（新增 nchecks 读取） |
| 2 | pick_failure 的 SELECT 缺 status 列 | status 回落分支永不触发 | SELECT 补 status |
| 3 | pick_failure 挑「无同类后继单」的失败单 | 四环在环②结构性死锁（实测 0/40 可完成） | 只挑有真实同类后继的失败单，无则回落旧行为 |
| 4 | reason 链条件表达式优先级 bug：summary=null 时整条 or 链塌缩为 None | m28940 教训落默认弱文案（evidence.checks.reason 明明有值） | summary 守卫只作用于 summary 项 |

**回归锁**：新增 3 个 pytest（新形态嵌套 checks / 旧形态顶层 checks 不变 / 无信号回落 status），全部断言不变式而非仅执行代码。

## ③ 计算结果（数字表，程序化注入零手抄）

**四环 SQL 时间线**（表 + 行 + 时刻原文，复算脚本=recompute_timeline.sql，输出=recompute_timeline.out）：

| 环 | 表 | 行 | 时刻（UTC） |
|---|---|---|---|
| 源 | tensor_dev_missions | 28940（failed） | finished_at=2026-12-02 05:23:04.134226 |
| ①写入 | negative_knowledge_ledger | 3516（negk:loop:28940） | registered_at=2026-12-02 05:23:04.277546（单完结后 143 ms） |
| ①写入 | knowledge_base | 3362（lesson:m28940） | created_at=2026-12-02 05:23:04.277546 |
| ②注入 | knowledge_injections | 26 行（m28999、m29069、m29078、m29090、m29092、m29158–m29186 等） | 首次 injected_at=2026-12-02 06:32:00（m28999 创建后 1 s） |
| ③命中 | knowledge_injections.citation_count / knowledge_base.cited_count | m28999 行 citation_count=3；kb 行 cited_count=17 | 最早 cited_at=2026-12-02 10:29:33（m29069，生产钩子）；末次=15:40:57 |
| ④下游 | citations.jsonl + citation_ref | used_in_step 已记录 | 2026-12-02.citations.jsonl |

**回路时延**（真实时刻相减，SQL 复算值）：

| 量 | 值 |
|---|---|
| 教训产生 → 首次注入 | 4135.7 秒（68 分 55.7 秒） |
| 首次注入 → 最早引用（全消费者） | 14253.0 秒（3 时 57 分 33 秒） |
| 首次注入 → 首注入消费者（m28999）引用 | 32937.0 秒（9 时 8 分 57 秒） |

**覆盖率**（2026-12-02，当日口径，实时值）：注入单 322 / 总单 370 = 0.8703（E2E 证据快照 15:40:57 时为 315/369=0.8537，差=实时流量新增，非误差）。

**命中**：hit_rate=0.64（11 命中 / 17 注入行，min_terms=3）；本单教训 negk:loop:28940 在 m28999 交付文本中 shared_terms=7 ≥ 3，记命中。

**测试**：test_context_package_loop.py（tests 目录）→ 12 passed, 1 skipped（含本单新增 3 个回归锁）。

## ④ 结果图

后端机制单，无场量云图（无物理场量可画，理由在此声明）；图=四环时间线 + 时延标注（matplotlib 生成，数据=SQL 复算值，非手抄）：

![memory loop four-ring timeline](memory_loop_timeline.png)

## ⑤ 注意点（踩过的坑 / 局限 / 适用范围）

1. **pre-deploy 标签是诚实标注**：环③命中=交付文本与条目的共享词机械归因（文本回溯），不是「该单提示词真的消费了该条」的证明。但生产钩子已在跑：m28999 创建后 1 秒即被注入、m29069 由生产钩子在 10:29:33 完成引用——回路在生产侧是活的。
2. **不重写历史**：m28940 的教训文本由生产钩子在 05:23:04 以旧（弱）reason 文案写入，本单的修复只影响**未来**教训；既有 DB 行原样保留（禁止伪造时间线）。
3. **覆盖率是首日本数**：分母=当日全部单（含未完结），接线当日口径，后续日应另看趋势，不宜跨日直接比。
4. **E2E 可重跑**：写入环幂等（IDEMPOTENT），引用计数如实累加；重跑不产生伪造时间线，只增加真实引用事件。
5. **适用范围**：本证据链绑定 tensorplatform 库的 4 张表（tensor_dev_missions / negative_knowledge_ledger / knowledge_base / knowledge_injections）；换库需重跑复算脚本。

## ⑥ 误差判定

**无外部数值基准**（机制接线单，非数值计算）——原因已显式声明。基准=**独立 SQL 复算**（第二实现路径：纯 SQL、零 Python，recompute_timeline.sql）：

| 关键量 | 证据 JSON 值 | SQL 复算值 | 偏差 | <3%？ |
|---|---|---|---|---|
| write_to_inject | 4136.0 秒 | 4135.72 秒 | 0.28 秒（0.007%） | 是 |
| first_injected_at | 2026-12-02 06:32:00 | 2026-12-02 06:32:00 | 0 秒 | 是 |
| lesson_created_at | 2026-12-02 05:23:04（秒精度） | 2026-12-02 05:23:04.277546 | 0.28 秒（0.007%） | 是 |
| coverage | 0.8537（15:40:57 快照） | 0.8703（更晚快照） | 实时漂移（新单实时注入），口径一致 | 不适用（非误差） |

**显式回答**：可对照的关键量（时延/时刻）偏差全部 <3%；覆盖率差异为实时流量漂移，非误差。
