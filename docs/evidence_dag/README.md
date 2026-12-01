# Evidence DAG —— 能力台账证据有向无环图（R73）

## 一、是什么

在 TensorPlatform 仓构建 **report → capability → evidence** 的机器可读证据 DAG：
把「报告（谁裁决）→ 能力（被裁决）→ 证据（裁决条目）」的证据关系建成有向无环图，
支持**矛盾检测**（同一能力下 PASS/FAIL 相反证据）与**可视化**（PNG）。

**零领域语义**：本实现不含任何域词条/域判据/域算例。能力 id、报告 id、域标签、
裁决词表全部作为**数据**从台账/报告语料/配置注入；代码只做结构运算。
测试夹具一律用**合成域名**（`cap.alpha` / `rpt-1` / `domain_a`）。

## 二、数据源与边规则

| 数据源 | 路径 | 内容 |
|---|---|---|
| 能力台账 | `artifacts/capability_ledger/capability_ledger.json` | 21 条能力 + 证据条目 |
| 报告语料 | `tests/fixtures/capability_ledger/reports_corpus.json` | 10 份报告 |
| 依赖边 | `config/capability_semantics.json` | 能力间 `depends_on` 声明 |
| 裁决映射 | `docs/evidence_dag/config.json` | stance → 极性（PASS/FAIL） |

**边六类**（`docs/evidence_dag/model.py`）：

| 边 | 方向 | 语义 |
|---|---|---|
| `asserts` | report → capability | 报告对能力作出**具体裁决**（强证据） |
| `covers` | report → capability | 报告覆盖某能力所属域（**粗粒度相关**，导航/可视化） |
| `has` | capability → evidence | 能力持有证据 |
| `sources` | report → evidence | 报告是证据来源 |
| `conflicts` | evidence → evidence | 同能力下**极性相反**证据对（矛盾） |
| `depends` | capability → capability | 能力间依赖 |

**矛盾判定**：`conflict_threshold=0`，同一能力下两证据极性差绝对值 > 0 即冲突
（PASS=+1 / PASS_CONDITIONAL=+0.5 / FAIL=-1）。

## 三、量化判据（机器可算，全部达标）

判据数字由 `artifacts/evidence_dag/criteria_report.json` **直读**（零手钞）：

| 判据 | 结果 | 数字 |
|---|---|---|
| (a) DAG 构建 | ✅ | 节点 41 ≥ 报告 10 + 能力 21；边 141 ≥ 2×41；无环 |
| (b) 4 个 GET 查询接口 | ✅ | by-capability / by-report / contradictions / visualization |
| (c) 矛盾检测 | ✅ | 命中 6（见 `query_contradictions.json`） |
| (d) 可视化 PNG | ✅ | `artifacts/evidence_dag/dag.png`（613 KB） |
| (e) 零领域语义门 | ✅ | 仓内词级扫描门：8 文件 / 37 词条 / 命中 0 |
| (f) 判据数字零手钞 | ✅ | 全部由输出文件直读 |

## 四、用法

```bash
# 构建 DAG
python3 -m docs.evidence_dag build --out artifacts/evidence_dag/dag.json
# 判据汇总
python3 -m docs.evidence_dag verify --dag artifacts/evidence_dag/dag.json
python3 docs/evidence_dag/criteria_report.py
# 4 个查询接口
python3 -m docs.evidence_dag query --dag ... --by-capability <cap_id>
python3 -m docs.evidence_dag query --dag ... --by-report <report_id>
python3 -m docs.evidence_dag query --dag ... --contradictions
python3 -m docs.evidence_dag query --dag ... --visualization
# 渲染 PNG
python3 -m docs.evidence_dag render --dag ... --out artifacts/evidence_dag/dag.png
# 测试（合成域名）
python3 docs/evidence_dag/tests/test_evidence_dag.py
# 域词渗漏自检
python3 tools/audit/domain_leak_scan.py --paths docs/evidence_dag
```

## 五、工件清单

```
artifacts/evidence_dag/
├── dag.json                    # DAG（节点+边+摘要）
├── verify.json                 # 判据预检
├── criteria_report.json        # 六判据终报（数字直读）
├── query_by_capability.json    # 查询接口①
├── query_by_report.json        # 查询接口②
├── query_contradictions.json   # 查询接口③（矛盾）
├── query_visualization.json    # 查询接口④（可视化数据）
├── dag.png                     # 可视化 PNG
└── domain_leak_scan.json       # 零领域语义门自检
```

## 六、注意点

* **covers 边是粗粒度**：报告正文出现某域标签即连到该域全部能力，用于导航/可视化，
  不参与矛盾判定（矛盾只看 `asserts` 对应的证据）。
* **多边不误判环**：`has_cycle` 用去重后的简单图判环，同一 (src,dst) 的
  `asserts`+`covers` 多边不重复计数。
* **真实数据矛盾**：台账里存在真实矛盾（某能力 contradicts vs conditional、
  某能力 contradicts vs supports_real），检测器如实命中（见 `query_contradictions.json`）。
* **局限**：本实现只读台账+语料+语义配置三个数据源；若后续报告入库（DB），
  需在 `builder.load_reports` 增加 DB 读取分支。
