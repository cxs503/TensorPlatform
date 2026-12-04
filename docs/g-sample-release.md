# G-SAMPLE 样本库上线 R1 — 通用样本 schema + 回填管线

> **任务**: m30164（task_key `g-sample-setup-r1`，锚点 `G-SAMPLE-SCHEMA`）
> **日期**: 2026-12-04
> **状态**: 完成 ✅
> **仓库**: TensorPlatform（平台共性机制，零领域语义）

---

## 1. 上线内容

G-SAMPLE 是平台的**通用样本库机制**：把各域计算产出的「输入→输出→参考→误差」
样本记录，用统一的结构契约（JSON Schema）+ 机械回填管线（校验/去重/入库/审计）
沉淀为可追溯、可去重、可审计的语料。

R1 交付四件东西：

| # | 交付物 | 路径 | 说明 |
|---|--------|------|------|
| 1 | 样本记录 Schema | `schemas/g_sample.schema.json` | draft 2020-12，结构契约，零领域词汇 |
| 2 | 回填管线 | `backend/services/g_sample/`（schema/backfill/store/cli） | 摄取→校验→去重→语料+报告；幂等入库+审计 |
| 3 | 存储 | `backend/models/g_sample.py` + `backend/migrations/133_g_sample_base.sql` | `g_samples` 表（已应用到生产 PG） |
| 4 | 测试 | `backend/tests/test_g_sample.py` | 24 项（含负向控制），全绿 |

## 2. 设计原则（零领域语义铁律）

- **Schema 只定结构，不定语义**：`domain` 是不透明标签（引擎永不解释），
  `inputs`/`outputs` 是自由 JSON 载荷；`validation_status` / `evidence_level`
  两个枚举是**平台级证据词汇**（PASS/FAIL/HONEST_FAIL/… 与 REAL/MOCK/STUB/…），
  不是领域语义。
- **领域约束走数据注入**：profile 片段（JSON Schema 数据）在验证时合并进基础
  schema（属性深合并、required 并集、allOf 追加），基础 schema 永不被改动。
  某域要约束自己的输入键/物理范围，写一个 profile JSON 即可，平台代码零改动。
- **测试夹具用合成域名**（`syn_domain_a`/`syn_domain_b`），全仓不出现任何学科/
  船型/几何类词汇。
- **数字零手抄**：报告里每个数字都由管线从记录计算（`report.json` /
  `run_summary.json`），图由 `docs/m30164/gen_figures.py` 从这些 JSON 生成。

## 3. 记录契约（g-sample/1.0）

必填：`schema_version`（const `g-sample/1.0`）、`sample_id`（`^GS-…$`）、
`domain`、`case_id`、`source_ref`、`inputs`、`outputs`、`validation_status`、
`provenance`（extracted_from/extracted_at/extractor）。
可选：`reference`（source+values）、`error_pct`、`evidence_level`、`tags`。
顶层 `additionalProperties: false` —— 领域字段想进来，必须走 profile。

## 4. 回填管线

```
[JSONL/JSON 工件] → iter_records → validate_record(基础schema ⊕ profile)
      → 内容摘要去重（sha256(canonical_json)）
      → accepted.jsonl + rejected.jsonl(带原因) + report.json
      → store.load_records（幂等，按 record_digest 跳过）
      → store.audit（从库里读回数字，永不信加载器自述）
```

CLI：

```bash
python3 -m backend.services.g_sample.cli backfill \
    --input corpus_a.jsonl --input corpus_b.json \
    [--profile profile.json] --out runs/xxx/gsample [--run-id xxx]
```

## 5. 验收证据（R1）

1. **schema 通过 jsonschema 校验**：`load_schema` 内置
   `Draft202012Validator.check_schema`；`test_schema_is_valid_draft_2020_12` 等
   24 项测试全过（`pytest backend/tests/test_g_sample.py` → 24 passed）。
2. **能力台账登记**：`feature_ledger` 锚 `G-SAMPLE-SCHEMA`（status=done）+
   `tensor_capability_registry` 行 `plat.gsample.backfill`（wired/tested=true，
   verified=false 待独立验证）。
3. **端到端演示运行**（合成语料，seed=30164，确定性可复现）：
   245 条读入 → 240 接受 / 3 非法 / 2 重复；入库 240，审计读回与管线报告
   逐域一致（`docs/m30164/gsample_run/run_summary.json`）。
4. **生产存储上线**：迁移 `133_g_sample_base.sql` 已应用到生产 PG
   （`g_samples` 表 + 2 索引，幂等）。

## 6. 局限与 R2 计划

- R1 只上线**机制**；真实域语料（船舶九学科等）的回填属于域仓职责，
  需要域侧提供「域记录格式 → g-sample/1.0」的适配器 + profile 数据。
- 旧 m1744 的船舶样本（`docs/sample.schema.json` 等）是域语义内容，
  保留在 docs/ 作历史参考，**不**作为本机制的输入；R2 由域仓出适配器后
  再回填进 `g_samples`。
- `verified` 保持 false：本单自测全绿，但独立验证（他人+gate）尚未发生。
- 生产 `g_samples` 表当前为空（不向生产库灌合成数据）；R2 回填真实语料后
  由 KPI/审计面消费。

## 7. 复现

```bash
cd backend && python3 -m pytest tests/test_g_sample.py -v   # 24 passed
python3 scripts/g_sample_release_run.py \
    --out docs/m30164/gsample_run --sqlite docs/m30164/gsample_run/gsample.db
python3 docs/m30164/gen_figures.py
```
