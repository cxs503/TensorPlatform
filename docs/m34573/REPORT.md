# m34573 · WITHHELD/honest-FAIL 判决的清偿编排器（Cure Orchestrator）

**战役节点**：P336-W3 / plan 9531 / node 902671 · **分支**：`agent/m34573` · **日期**：2026-12-22

---

## ① 案例介绍（问题与物理/治理背景）

平台的能力审计（`tools/audit/capability_audit_cli.py`，21 项能力）与已发布报告的误差表
持续产生两类"未清偿判决"：**WITHHELD**（证据不足，审计判级低于自述）与 **FAIL**
（报告误差表中的机器可查失败行）。这些判决若长期滞留，会变成验证欠账：没有人系统性地
生成"不降标"的后继验证任务、执行并回写台账。本单交付一个**平台工具**
（`tools/cure_orchestrator/`），把"判决 → 清偿任务 → 证据 → 台账升级"做成闭环：

```
capability_audit(WITHHELD) ─┐
                            ├─→ 扫描器(判据四元组) → 生成器(不降标任务) → 执行器(探针+证据)
报告误差表(FAIL 行)        ─┘                                              → 升级器(台账+清偿账本)
```

**判据四元组** = （被测量 measured, 阈值 threshold, 比较方向 direction, 验证命令/工件 artifact），
与 P336-W3 n03（判据可算性静态门）的定义一致。**不降标** = 后继任务的阈值字符串与源判定表
**逐字符一致**（C2），且每个任务强制携带 ≥1 负控 + ≥1 收敛判据（C3）。

## ② 怎么做的（方法/流程/工具链）

| 组件 | 文件 | 职责 |
|---|---|---|
| 扫描器 | `scanner.py` | ① `capabilities.json` 中 `graded_level==WITHHELD` 的条目；② `tensor_reports`（psql 只读，固定种子抽样 20 份）markdown 误差表的 FAIL/PASS 行 → 判据四元组 |
| 生成器 | `generator.py` | FAIL/WITHHELD → 清偿任务；C2 逐字符继承断言；C3 负控+收敛注入；C4 对 seed-corpus/v1（1888 节点）做字符 3-gram Jaccard 去重 |
| 执行器 | `executor.py` | 命令白名单（python3/python/pytest）、无 shell、超时熔断；探针契约 = stdout JSON `{"checks":[{name,kind,passed,detail}]}`，kind∈main/negative/convergence；无命令任务如实记 `deferred` |
| 升级器 | `upgrader.py` | SQLite 清偿账本（cure_entries/evidence_checks/source_provenance）+ 能力台账升级（WITHHELD→REAL，附证据链 sha256）+ C5 双 SQL 双算 |
| 探针 | `probes/*.py` | 4 个真实清偿探针（只读调用 ：8002 船舶平台 API） |

**4 个真实探针**（全部通过，证据落 `docs/m34573/evidence/`）：

1. `shiphull.generate`：生成 Cb=0.7 船体，排水体积 vs Lpp·B·T·Cb 相对误差 2.4e-5（≤1%）；
   负控 Cb=0.99→400、Lpp=0→400；收敛=两次调用逐字节一致 + Cb∈{0.6,0.7,0.8} 三档复测。
2. `stdmodels.lookup`：4 正典模板可检索，KVLCC2 主尺度 vs 公开参考值（320/58/20.8/0.85）
   误差 0；负控未知模板→404；收敛=模板→生成回路 Cb 闭合 ≤1%。
3. `calc.resistance`：R_T 随航速单调；P_E=R_T·V·0.5144 恒等式误差 ~1e-4；ITTC-78 摩擦线
   反推湿面积极差/均值 ~4e-4（≤1%）；负控负航速→500 拒绝；收敛=加密 5 点航速复测。
4. `geometry.hydro_curves`：静水体积恒等式 ≤1%（T∈{4,5,6} 复测）；负控未知模板→404。

## ③ 计算结果（程序化注入，源 `docs/m34573/metrics.json` 与 `c1_eval.json`）

| 判据 | 门槛 | 实测 | 结论 |
|---|---|---|---|
| C1 判据行级 precision（20 份金标准报告，73 行人工标注） | ≥0.95 | **0.9688**（62/64） | ✅ |
| C1 判据行级 recall | ≥0.90 | **0.9688**（62/64） | ✅ |
| C2 继承阈值逐字符一致违例 | =0 | **0**（14 任务） | ✅ |
| C3 负控+收敛覆盖 | 100% | **100%**（14/14） | ✅ |
| C4 去重重复率（Jaccard≥0.8） | ≤5% | **0%**（0/14） | ✅ |
| C5 双 SQL 双算差异 | ≤1% | **0.0**（4 升级条目，孤儿=0） | ✅ |
| 管线漏斗 | — | 58 判据行 → 14 任务 → 4 执行 → 4 通过 | 10 如实 deferred |

扫描明细：audit WITHHELD 14 行 + 报告 FAIL 0 / PASS 44 行（本轮抽样中 FAIL 行 0：
20 份样本报告的误差表以 PASS 为主，FAIL 行清偿由合成夹具与金标准中的 FAIL 行覆盖测试）。

## ④ 结果图

- `fig1_funnel.png` — 清偿管线漏斗（判据行→任务→执行→通过）。
- `fig2_c1_per_report.png` — 20 份报告逐份 precision/recall 与 0.95/0.90 门线。
- `fig3_c5_dual_sql.png` — C5 双 SQL 双算逐能力对照（两条独立计算路径完全一致）。

（图由 matplotlib 从 metrics.json / c1_eval.json 程序化生成，零手抄。）

## ⑤ 注意点（踩坑/局限/适用范围）

1. **honest-FAIL 不可覆盖**：升级器只产生**后继判决**（新证据新判决），绝不改写原报告；
   验证未通过记 `honest_fail`，deferred 任务如实欠账（本轮 10 个 WITHHELD 能力无现成探针，
   全部 deferred 并给出原因 `no_runnable_command`）。
2. **台账自述 vs 审计判级**：4 个被清偿能力在能力台账里 `claimed_level` 已是 REAL
   （审计判 OVERCLAIM）。升级器不重复升级，而是把探针证据**追加进证据链**
   （`evidence_backed_claim` 事件），把"自述"变成"有证据支撑的声明"。
3. **金标准标注主观性**：73 行候选行由本智能体逐行人工判读（规则：判决词+阈值/容差/要求
   单元格非空且非说明性行），标注文件 `gold_standard.json` 随仓提交可复审。
4. **残余误差（未清零，如实记录）**：2 FP = 负对照说明行（"不适用（负对照，>5% 判据通过）"
   被误判为判据行）；2 FN = 零参考行（误差单元格以"不适用（零参考）"开头，隐含门判定被
   说明文字干扰）。修复方向：负对照关键词表 + 零地板误差模式。
5. **抽样偏差**：报告样本为"含表格+判决词"的报告池固定种子抽样（seed=34573），偏向后置
   benchmark 报告；FAIL 行占比低是样本特性，不是扫描器缺陷。
6. **零领域语义边界**：编排器内核（扫描/生成/执行/升级）不含领域词条；4 个探针按
   `tools/capability_audit/probes.py` 先例携带端点常量（审计探针模式），域数据经 API 注入。

## ⑥ 误差判定（关键量 vs 基准，逐项）

| 关键量 | 基准/门槛 | 实测 | 误差/差距 | 是否达标 |
|---|---|---|---|---|
| C1 precision | ≥0.95 | 0.9688 | 差距 +0.0188（超出门槛方向） | ✅ 是 |
| C1 recall | ≥0.90 | 0.9688 | 差距 +0.0688 | ✅ 是 |
| C2 违例数 | 0 | 0 | 0 | ✅ 是 |
| C3 覆盖率 | 100% | 100% | 0 | ✅ 是 |
| C4 重复率 | ≤5% | 0% | -5pp | ✅ 是 |
| C5 双算差异 | ≤1% | 0.0% | 0 | ✅ 是 |
| 探针主判据（体积/功率/摩擦线恒等式） | ≤1% | 2.4e-5 ~ 9e-4 | 全部 <3% | ✅ 是 |

**六项机器判据全部达标（C1–C5 全过）**；无 honest-FAIL 需要记录——但 10 个 WITHHELD
能力的清偿任务因无可执行探针而 deferred，属如实欠账而非失败。

## 审计链

- 模块：`tools/cure_orchestrator/`（7 文件 + 4 探针 + 16 pytest 全过）
- 运行产物：`artifacts/cure_orchestrator/`（metrics/cure_tasks/criteria_rows/upgrade_events/
  cure_ledger.sqlite3/capability_ledger_upgraded.json）、`runs/cure_orchestrator/`（14 证据文件）
- 提交证据：`docs/m34573/`（本报告 + gold_standard.json + c1_eval.json + metrics.json + 图×3 + 证据×4）
