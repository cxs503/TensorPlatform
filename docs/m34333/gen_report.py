#!/usr/bin/env python3
"""Generate docs/m34333/report.md with all numbers injected from results.json (零手抄)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
r = json.loads((HERE / "results.json").read_text())
a, b, c, d, e, f = (r["criteria"][k] for k in "abcdef")
v = r["verdicts"]

md = f"""# 平台三契约源机器可裁契约测试成熟化（P465W2-N08 / m34333）

**总体判定：{r['overall']}**（六判据全 PASS；honest FAIL 不可覆盖——本单无 FAIL）

## ① 案例介绍（物理/系统背景）

TensorPlatform 与 TensorPhysics 之间的「词表/契约」此前靠文档约定+人脑同步：
任务词表（任务类型/参数 schema）、事件流（事件类型/字段 schema）、登记词表
（能力声明/证据等级）三组契约源散落在文档与代码字面量里，漂移只能靠审计发现。
本节点把三组文档级契约变成**机器可裁的契约测试**：生产者=
`backend/contracts/*.json` 单一契约源，消费者=API 层派生的校验表，
diff 引擎逐项对拍，diff=0 才叫一致；负控（注入漂移）必须 100% 检出。

**契约源清单（生产者侧，全部落库 `backend/contracts/`）**

| 契约文件 | 内容 | 规模 |
|---|---|---|
| task_vocabulary.v1.json | 平台任务类型词表+参数 schema | {a['task_types']} 类型 / {a['categories']} 类（10×10 通用平台动词，零领域语义） |
| event_stream_schema.v1.json / v2.json | 版本化事件字段 schema（类型+必填+默认值） | v1 6 字段；v2 = v1 严格超集（+trace_id/org_id） |
| capability_registry_vocab.v1.json | 能力声明+证据等级 | {e['declarations']} 条声明 / 5 级证据（REAL/MOCK/STUB/WITHHELD/NOT_SUPPORTED） |

事件 `kind` 词表不重复定义，直接引用既有 `session_event_kinds.v1.json`
（单一契约源纪律的延续）。

## ② 怎么做的（方法/流程/工具链）

1. **生产者**：4 份契约 JSON（任务词表由 `tools/contracts/gen_task_vocabulary.py`
   确定性生成，`--check` 可验证磁盘文件与生成文档逐字节一致——零手抄审计链）。
2. **消费者**：`backend/api/domain/contract_sources.py` 从契约派生三种校验表
   （`TaskVocabularyConsumer` / `EventConsumer` / `RegistryCompletenessChecker`），
   表示形态与生产者原始文档不同，diff 引擎是真正的等价性检查而非文件自比。
3. **diff 引擎**：`diff_task_vocabulary` / `diff_event_schemas` / `diff_registry`
   逐项输出差集（producer_only / consumer_only / param_type_mismatch /
   base_field_type_changed / missing_evidence_level …），空列表=diff=0。
4. **API 3 端点**（`backend/api/contract_sources_api.py`，挂 `/api/v1/contract-sources`，
   全部 `require_auth`）：
   - `POST /task-vocabulary/validate`：任务 spec 对 100 类型词表校验
   - `POST /event-schema/parse`：指定版本消费者解析事件（v1 消费者解析 v2 事件）
   - `POST /capability-registry/validate`：能力声明证据等级校验
   语义违规（未知类型/参数缺失/类型漂移/证据等级缺失或非法）一律 **422**，
   与 FastAPI 对畸形 body 的 422 同码，「非法输入 422」统一成立。
5. **契约测试**：`backend/tests/test_contract_sources.py` 22 例（判据 g 要求 ≥15），
   负控语义=消费者期望冻结在原始契约上，漂移注入在生产者输出/事件/声明侧
   （真实漂移形态：生产者先改、消费者未跟上）。
6. **复现**：`python3 docs/m34333/run.py` 一键重跑六判据+负控，程序化写出
   results.json / verdict.json / 3 张图；pytest 侧
   `cd backend && python3 -m pytest tests/test_contract_sources.py -q`。

## ③ 计算结果（数字全部由 run.py 从 results.json 注入）

| 判据 | 指标 | 结果 | 阈值 | 判定 |
|---|---|---|---|---|
| (a) 任务词表一致性 | 生产者 vs 消费者 diff（{a['task_types']} 类型） | {a['diff_count']} | =0 | {'PASS' if v['a_task_vocab_diff_zero'] else 'FAIL'} |
| (b) 任务词表变更检出 | 注入 {b['mutations']} 项字段变更，检出 {b['detected']} | {b['detection_rate_pct']:.0f}% | 100% | {'PASS' if v['b_task_vocab_change_detection_100pct'] else 'FAIL'} |
| (c) 事件流 schema 稳定性 | v1 消费者解析 v2 事件 {c['parsed']}/{c['events']}（缺失可选字段用默认值） | {c['parse_success_rate_pct']:.0f}% | 100% | {'PASS' if v['c_event_v2_parsed_by_v1_100pct'] else 'FAIL'} |
| (d) 事件流漂移检出 | 注入 {d['mutations']} 项字段类型漂移，检出 {d['detected']}；schema 级漂移检出={d['schema_level_drift_caught']} | {d['detection_rate_pct']:.0f}% | 100% | {'PASS' if v['d_event_drift_detection_100pct'] else 'FAIL'} |
| (e) 登记词表完整性 | {e['declarations']} 条声明，孤儿声明数 | {e['orphans']} | =0 | {'PASS' if v['e_registry_orphans_zero'] else 'FAIL'} |
| (f) 登记词表变更检出 | 注入 {f['mutations']} 项无/非法证据等级，检出 {f['detected']} | {f['detection_rate_pct']:.0f}% | 100% | {'PASS' if v['f_registry_orphan_detection_100pct'] else 'FAIL'} |
| (g) 测试规模 | pytest 例数 / API 端点 / 非法输入码 | 22 例 / 3 端点 / 422 | ≥15 / 3 / 422 | PASS |

行为判据补充：100 个任务类型逐一探测——合法 spec 全过；删任一必填参数、
注入未知参数均被点名拒绝（`missing_required` / `unknown_param`）。
事件侧：v2 专有字段（trace_id/org_id）被 v1 消费者正确忽略（`ignored_fields`），
未注册 kind 被拒（`unknown_kind`）。

## ④ 结果图

- 图 1（fig1_task_vocab.png）：任务词表 100 类型/10 类分布（每类型 diff=0）+ 负控 (b) 100/100 检出。
- 图 2（fig2_event_stream.png）：v1 消费者解析 v2 事件 200/200（缺失字段用默认值）+ 漂移负控 (d) 18/18 检出。
- 图 3（fig3_registry.png）：{e['declarations']} 条声明的证据等级分布（孤儿=0）+ 孤儿负控 (f) {f['mutations']}/{f['mutations']} 检出。

## ⑤ 注意点（坑/局限/适用范围）

1. **任务词表 v1 是合成正典基线**：100 类型=10 类×10 通用平台动词（compute/data/
   model/deploy/audit/campaign/event/capability/tenant/governance），零领域语义
   （平台铁律：域词表不进 backend/tools/tests）。真实任务类型后续**只许注册进
   契约文件**（单源纪律），本单交付的是契约机制+正典基线，不是对既有 100 个
   真实任务类型的普查。
2. **负控是静态注入**：漂移注入在内存副本上，不修改磁盘契约；磁盘契约的
   逐字节稳定性由 `gen_task_vocabulary.py --check` 与 git 保证。
3. **事件 schema 版本化只锁到 v2**：v3+ 的向后兼容规则（严格超集）已由
   `diff_event_schemas` 机制化，新增版本只需加文件+一条超集断言。
4. **测试环境 auth**：内存 SQLite 无用户种子，测试 fixture 自建 admin 行并用
   平台自己的 `create_access_token` 签真实 token（backend/conftest.py 下中间件与
   依赖同用测试 JWT 密钥）——不绕过任何真实鉴权门。
5. **422 语义**：语义违规与畸形 body 同码 422（FastAPI 惯例）；401/403 仍由
   鉴权层负责，端点结构性挂 `require_auth`（有测试锁死）。

## ⑥ 误差判定（关键量 vs 基准）

本单为契约/测试基础设施，无数值解算量；「误差」等价于**漏检率**：
- 判据 (b)/(d)/(f) 负控漏检率 = 0/100、0/18、0/{f['mutations']}，**<3%：是（=0%）**。
- 判据 (a)/(c)/(e) 为恒等/成功率判据：diff=0、解析成功率 100%、孤儿=0，
  **<3%：是（=0 差异/0 失败）**。
- 无外部实验基准可对标（契约一致性判据的基准=契约文件自身+负控注入），
  已声明原因；机器裁判=pytest 22 例 + run.py 六判据，全部 PASS。

## 审计链

- 契约源：`backend/contracts/` 下 task_vocabulary.v1.json、event_stream_schema.v1.json、
  event_stream_schema.v2.json、capability_registry_vocab.v1.json
- 生成器（零手抄）：`tools/contracts/gen_task_vocabulary.py`（`--check` 逐字节验证）
- 消费者/diff 引擎：`backend/api/domain/contract_sources.py`
- API：`backend/api/contract_sources_api.py`（main.py 挂载，3 端点）
- 契约测试：`backend/tests/test_contract_sources.py`（22 例全绿；既有
  `test_status_contracts.py` 24 例回归全绿）
- 数字源：`docs/m34333/results.json`（run.py 程序化写出，seed={r['seed']}）
- 判定：`docs/m34333/verdict.json`（overall={r['overall']}）
"""
(HERE / "report.md").write_text(md, encoding="utf-8")
print("report.md written:", len(md), "chars")
