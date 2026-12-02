# m29561 — KPI-TOOLS-5 返修轮1：运行工件入库（L1→L4 证据链闭合）

## 根因（前轮 m29437 为何仅 L1）

m29437 的运行工件落在 `runs/KPI-TOOLS-5/20261202T183538Z/`（36 个文件）。
推送门（`tp_pusher.py` v5.4 变更清单）对 `^(artifacts?/|runs/|results[-/]|REPORT_GATE)`
一律滤除（"36 个文件被门禁滤除"，merge commit 499d04ab6 仅 3 个文件入库）。
机器复核（`maturity_gate.py::files_exist`）在审计工作树里找不到
`run_artifacts` → L2/L3/L4 逐级缺 `run_artifacts(工件缺失)` → 仅 L1。

**教训**：`runs/` 是纯记录区，永不上 GitHub；凡需要机器复核存在性的运行工件，
必须落在 `docs/m<本单号>/` 每单独享路径（v5.6 布局归一门 + v5.8 F3 docs/ 图放行）。

## 本单修复

1. 在本树重跑入口（零代码改动，实现面 m15147/m15199/m29437 已成熟）：

   ```
   python3 scripts/run_kpi_tools_5.py --out-dir docs/m29561/runs/KPI-TOOLS-5
   ```

   → `docs/m29561/runs/KPI-TOOLS-5/20261202T211809Z/`（11 个工件 + LATEST 指针），
   verdict=PASS，REAL 10/5 类，27/27 不变式，11 项 ref-vs-got 全 <3%
   （max rel_err=2.827e-16），API 集成 4 端点全 200。

2. 12 个新文件全部通过推送门模拟（`_EXCLUDE`/`_EXCLUDE2`/他单段/ship 词表 0 命中；
   docs/ 下 png 走 v5.8 F3 放行）。

3. `EVIDENCE.json`（`build_evidence.py` 从工件程序化生成，零手抄）按
   `maturity_gate.py::SCHEME` 的键给出 L4 全量证据：
   impl_files(10) + entry + run_artifacts(11) + integration_callers(3) +
   benchmark(ref/got/abs_err/rel_err/tolerance 逐行) + repro_cmd + tests(4 文件)。

## 机器复核对照（maturity_gate 判据逐条）

| 判据 | 值 | 复核方式 |
|---|---|---|
| impl_files 存在且非占位 | 10 文件，9/10 过 impl_real（harness.py 的 6 处 "PASS" 为裁决词表误命中，非占位） | `files_exist`+`impl_real`（ok>0 即过） |
| entry 存在 | `scripts/run_kpi_tools_5.py` | `files_exist` |
| run_artifacts 存在 | 11 文件（本树 docs/m29561/…，随分支入库） | `files_exist` |
| integration_callers grep 复核 | `backend/main.py:578` 挂载 router；仓内 .py 有引用 | `callers_verified` |
| benchmark 数值对照 | 27 行 ref/got/误差（summary.max_rel_err=2.827e-16） | `has_numbers` |
| repro_cmd 可复现 | `python3 scripts/run_kpi_tools_5.py --out-dir docs/m29561/runs/KPI-TOOLS-5`（本单实跑 rc=0） | 字符串 + 实跑 |

## 测试

`pytest tests/test_external_tools.py tests/test_external_tools_benchmark.py
tests/test_external_tools_partial.py tests/test_external_validity.py`
→ **68 passed**（本单实跑）。
