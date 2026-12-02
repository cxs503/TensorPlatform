# 交差核验：m8637（FEAT-OSS-PLAYBOOK）—— OSS→知识→开发改进五步正典

**审计单**：m29078（board-audit）｜**对象**：m8637（TensorPlatform，已 succeeded，PR #831 merged）
**判级**：**L3**（系统集成）｜**落表**：`tensor_maturity_verdicts` id=976（gate_state=pending，待平台门裁）
**日期**：2026-12-02

---

## ① 案例介绍（审计对象与背景）

本单是**交差核验**（非重做）：对已结榜的 m8637（FEAT-OSS-PLAYBOOK）做三件套取证与判级。
m8637 的交付物是**方法论正典**而非物理场求解器——把 LBM 战役跑通的
「开源仓普查→单仓深盘→[OSS-SOL] 机器块落库→TensorKnowledge 四契约→GAP 锚点消费」五步闭环
固化为可机检正典（`docs/oss-to-tk-playbook.md`），并配套两个机器门工具
（`machine_blocks.py` 块校验器、`playbook_metrics.py` 五步度量+四门限）与出图工具。

**审计判据**（任务书）：三件套是否真存在（run_artifacts / benchmark ref-vs-got / repro_cmd 可执行）；
基准裁判 = `tensor_benchmark_cases` 对 `anchor_slug='FEAT-OSS-PLAYBOOK'` 的行；报告六段是否齐全。

## ② 怎么做的（取证路径）

1. **读库**：`tensor_dev_missions` id=8637（result JSON，含 checks/on_disk_changes/PR#831）；
   `tensor_reports` id=9945（六段报告全文）。
2. **读工作树**：当前工作树（m29078）含 m8637 的「matured」交付（6 文件，artifacts 被门禁滤除）；
   `git show a75a00da7` 取回被滤除的 4 个 run_artifacts 原件并逐字段核验。
3. **实测复现**：执行正典 §5 全部四条只读复现命令（pytest / machine_blocks / playbook_metrics / plot）。
4. **查基准裁判**：`SELECT ... FROM tensor_benchmark_cases WHERE anchor_slug='FEAT-OSS-PLAYBOOK'` → **0 行**。
5. **查集成调用方**：`grep -rn` 全仓找 machine_blocks / playbook_metrics 的真实代码调用者。

## ③ 计算结果（三件套核验表）

| 三件套 | 判定 | 证据 |
|---|---|---|
| **run_artifacts 文件** | ✅ 真存在 | `git a75a00da7:artifacts/oss_playbook/metrics_2026-11-09.json`（1519 B，四门限+五步度量，逐字段核验与报告一致）；`doc_claims_check.txt`（13/13 ALL_OK）；`build_report.py`/`post_report.py`。注：被门禁从「matured」交付滤除（commit 38f03f440），仅存 git 历史——符合「artifacts 不上 GitHub」规则 |
| **benchmark ref vs got** | ⚠️ 基准裁判缺位 | `tensor_benchmark_cases` 对 FEAT-OSS-PLAYBOOK **0 行**（表内 60+ anchor 无此 slug）。正典自设四门限为唯一 ref：deep 0.75≥0.70 PASS / anchored 0.1122≥0.50 **FAIL**（诚实）/ pointer 0.9694≥0.80 PASS / consumed 0.3333≥0.30 PASS；文内 13 条数字声明对库自洽 13/13（误差 0%） |
| **repro_cmd 可执行** | ✅ 全部实测可跑 | ① `pytest tests/tools/test_oss_playbook.py -q` → **9 passed**；② `machine_blocks docs/oss_inventory` → 190 块（16 OSS-INV+174 OSS-SOL）；③ `playbook_metrics --psql …` → 四门限输出；④ `plot_playbook_metrics` → PNG（2100×616） |

**报告六段**：`tensor_reports` id=9945 六段齐全（①案例②方法③结果④图⑤注意⑥误差判定），
⑥ 明确声明「无物理场量、无解析/实验基准（纯流程正典化），不适用 <3%」→ 替代判据=文内数字对库自洽 13/13（0%），
并诚实登记 anchored_ratio 门限 FAIL（设计意图：门限对存量债不放水）。

**集成调用方**（L3 依据）：
- `tools/oss_inventory/lammps_sph_multiphase_report.py:29`（m8684，SPH 域）—— `from tools.oss_inventory.machine_blocks import parse_text, summarise, validate`，本单实测 import 成功；
- `docs/oss_inventory/OSS-INV-lammps-sph-multiphase.md:105` —— 「过平台校验器 `machine_blocks --strict`（0 违规）」；
- `docs/oss_inventory_sph/2026-11-09_SPHinXsys_deep_dive.md:182` —— 「`machine_blocks` 契约，--strict 校验通过」；
- `docs/oss_inventory/family-set-v1/REPORT.md:608` —— 「FEAT-OSS-PLAYBOOK … 可抽成跨域套路（DG/SPH 复用）」。

## ④ 结果图

**无图**（本单为纯审计/文档核验，无物理场量；审计对象 m8637 的图 `docs/oss_playbook_metrics.png`
已在原单交付并随 PR #831 入库，本单不重复出图——理由：交差核验的产出是判级与证据指针，不是新数值）。

## ⑤ 注意点（踩过的坑/局限）

- **m8637 工作树已回收**：`/root/tp-agent/work/m8637` 不存在，取证只能从当前工作树（m29078）+ git 历史（a75a00da7）进行；run_artifacts 需 `git show` 取回。
- **快照语义**：`metrics_2026-11-09.json` 是 2026-11-09 只读快照（32 仓/196 条）；当前库态（2026-12-02）已增长至 33 仓/458 条，复现命令输出与快照不同——正典 §6 已声明「引用条数必须带时间戳」，属预期。
- **出图字体**：`plot_playbook_metrics.py` 用 DejaVu Sans 渲染中文标签有缺字形警告（方框），仅影响图面美观不影响数据。
- **判级边界**：L4 不授予（无注册基准 case）；L5 不主张（无外部文献/实验锚）。「附百页报告不改变级别」——本单按功能实质判 L3。

## ⑥ 误差判定

本单无物理场量，**不适用「关键量误差 <3%」**（与 m8637 原报告一致，纯流程正典化）。
替代判据（文内数字对库自洽）：
- 13 条数字声明逐条对 SQL 复核 → **13/13 命中，误差 0%**（`doc_claims_check.txt`）；
- 四门限 ref-vs-got：deep 0.75/0.70（PASS）、pointer 0.9694/0.80（PASS）、consumed 0.3333/0.30（PASS）、
  anchored 0.1122/0.50（**FAIL**——诚实登记，设计意图非缺陷）；
- 工具行为：pytest **9 passed**（合成域中立夹具）。

**显式回答**：本单无 <3% 基准可对照（无物理场、无注册基准 case），已按报告纪律声明原因，不粉饰。

---

### 交付物
- `docs/board_audit/m29078/write_verdict.py` —— 落表脚本（INSERT + 回读校验，已执行）
- `tensor_maturity_verdicts` id=976 —— 判级 L3，gate_state=pending（待平台门裁）
- 本报告 —— 六段齐全，交差核验结论
