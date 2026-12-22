# 提案聚合播种管线成熟化：仲裁→播种→激活链路的机器门自动化闭环（m34444 / p9047seed-n11）

> 物理域 platform-mechanism · 仓 TensorPlatform · 分支 agent/m34444
> 上层战役 plan 9047（冰区航行全流程）· 本波 plan 9495（wave3 仲裁 m34167 播种，11 节点）

## ① 案例介绍（背景 / 对象 / 参数）

**物理/机制背景**：本生态的「提案→仲裁→播种→激活」链路此前由上层智能体**人工**完成。
wave3 仲裁（m34167）对提案者 12640/12642 的 10 条提案做了「两两正交、0 合并 0 裁掉」的
判定并播种成 plan 9495（11 节点 = 10 提案 + 1 平台自优化）。但链路的**中间观测**
（相似度矩阵、门逐项结果）没有落成机器可读工件——唯一机器可读的记录是播种进库的
plan 9495 本身。这就是本单要复现并关闭的**遥测缺口**：链路跑完了，却没有任何机器
判据能回答「再跑一遍是否一致 / 门是否真能抓错 / 本波 plan 是否真的全绿」。

**对象**：plan 9495（`source_mission_id=34167`，`parent_plan=9047`，status=active）。

| 参数 | 值 | 来源 |
|---|---|---|
| 节点数 | 11 | plan 9495 快照 |
| 里程碑数 | 3 | plan 9495 快照 |
| 成熟化单数 | 5 | 节点 metadata.is_maturity |
| 全库 ext_id 宇宙 | 919 条 | DB 只读导出 |
| 节点数上下界 | [5, 12] | config/proposal_seeding.json |
| 成熟化单下限 | 2 | config/proposal_seeding.json |
| 相似度阈值 (3-gram Jaccard) | 0.55 | config/proposal_seeding.json |

## ② 怎么做的（方法 / 流程 / 工具链）

把遥测缺口转成**三条机器判据**（数字/布尔断言），全部由既有机器门 `gate.check_plan`
**独立复核**（门不是播种器的自我声明），新增不变量层
`tools/proposal_seeding/invariants.py` + 基线驱动 `m34444_baseline.py`：

1. **C1 幂等**：把 plan 9495 的 10 条提案节点（n01–n10，平台自优化节点 n11 除外）
   重建为提案工件，跑「聚合→播种」两次，ext_id 序列**逐字节**比对；
2. **C2 负控**：对 plan 9495 规范形态（DB 节点 ID 依赖 → 计划内序号依赖）注入
   环 / 越界依赖 / 幻觉 ext_id 三类负控，门必须 3/3 抓住；
3. **C3 回归基线**：plan 9495 重放，8 项硬校验全绿 **且** Kahn 拓扑序与里程碑展开序
   **逐位一致**。

工具链：`aggregate`（3-gram Jaccard 并查集）→ `seed`（ext_id 内容定址 / 里程碑分块 /
构造性无环 DAG）→ `gate`（8 项硬校验）→ `invariants`（C1/C2/C3 断言）→ pytest
（17 例，零领域语义夹具）。数字全部从 `artifacts/*.json` 程序化注入，零手抄。

## ③ 计算结果（数字表，程序化注入）

**总判定：PASS**（C1=PASS，
C2=3/3，
C3=8/8 全绿，
拓扑序匹配=True）

**C1 幂等**（2 次运行，10 条 ext_id）：

| 项 | 值 |
|---|---|
| identical_ext_ids | True |
| identical_aggregate_counts | True |
| 判定 | PASS |

机器生成的 ext_id 序列（两次运行逐字节一致）：

```
p9047seed-n01-hump-api
p9047seed-n02-cap-1b51ff0b
p9047seed-n03-cap-72e13e91
p9047seed-n04-lindqvist
p9047seed-n05-dem-blocked
p9047seed-n06-honest-fail
p9047seed-n07-cii-kpi-res
p9047seed-n08-fem-winkler-penalty
p9047seed-n09-mmg
p9047seed-n10-lbm-dem
```

**C2 负控**（3 类注入，独立门复核）：

| 负控 | 注入 | 门抓住 | 触发的硬校验 |
|---|---|---|---|
| cycle | 首尾节点互加反向依赖 | True | dag_acyclic |
| dep_outside_plan | 中间节点依赖计划外序号 99 | True | deps_within_plan |
| hallucinated_ext_id | 节点 ext_id 改为全库既有值 | True | ext_id_unique_global |

**C3 回归基线**（plan 9495 重放，8 项硬校验）：

| 硬校验 | 结果 |
|---|---|
| node_count_range | PASS |
| ext_id_unique_intra | PASS |
| ext_id_unique_global | PASS |
| repo_whitelist | PASS |
| dag_acyclic | PASS |
| deps_within_plan | PASS |
| milestone_coverage | PASS |
| maturity_count | PASS |

拓扑序 = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]；里程碑展开序 = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]；
逐位一致 = True（首个分歧位 = None）。

**C4 回归测试**：`pytest tests/test_proposal_seeding.py tests/test_proposal_seeding_invariants.py`
= **41 passed**（既有 24 + 新增 17，零领域语义夹具）。

## ④ 结果图

- 图1：plan 9495 回归基线 8 项硬校验（8/8 全绿）+ 拓扑序匹配。
- 图2：三类负控注入后独立门 3/3 全部抓住。
- 图3：C1 幂等——同一输入 2 次运行 ext_id 序列逐字节一致。

（本单为平台机制任务，无连续物理场量，故无「场量云图」；图均为判据可视化，
理由在此显式声明。）

## ⑤ 注意点（坑 / 局限 / 适用范围）

1. **机器 ext_id ≠ 人工 ext_id**：C1 的机器 slug（标题前 3 个拉丁词）与 wave3 人工
   仲裁的自定义 slug（如 `ice-resist-unify`）不同——这是**预期**的，C1 判的是
   「同输入两次运行一致」（幂等），不是「复现人工 slug」。人工 slug 的复现属于
   m8405 的四通道匹配问题，不在本单口径。
2. **全局 ext_id 宇宙含本计划自身**：plan 9495 的 ext_id 本就在全库宇宙里（同源 DB），
   C3 用 `exclude_ext_ids` 排除自身后判「无碰撞」——这是「原地重播种」场景的正确口径，
   不是把自身碰撞粉饰成通过。
3. **拓扑序判据依赖构造性**：C3 的「拓扑序==里程碑序」只对「里程碑内串联 + 依赖只指
   更早节点」的合法 plan 成立；手工改 plan 破坏该构造时，本判据会给出首个分歧位。
4. **适用范围**：本不变量层只认识 plan/node/ext_id/milestone/repo（零领域语义），
   换任何物理域都无需改代码；域内容经 DB 快照工件注入。

## ⑥ 误差判定（关键量 vs 基准，逐项）

本单判据为**布尔/整数**机器判据（非连续物理量），「<3% 误差」口径不直接适用，
逐项显式回答如下：

| 关键量 | 基准 | 实测 | 判定 |
|---|---|---|---|
| C1 ext_id 序列一致性 | 逐字节一致 | True | 达成 |
| C2 负控捕获率 | 3/3 | 3/3 | 达成 |
| C3 硬校验全绿 | 8/8 | 8/8 | 达成 |
| C3 拓扑序匹配 | 逐位一致 | True | 达成 |
| C4 回归测试 | ≥10 全绿 | 41 passed | 达成 |

**结论**：四条机器判据全部达成，总判定 **PASS**。无连续物理量，故无
「<3%」数值误差项；若下一波同口径复测出现任一项未达成，即 honest FAIL（不覆盖）。
