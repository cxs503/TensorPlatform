# P336W3-N05 · NOT_SUPPORTED 未交付节点正式关闭协议

**战役节点**：P336W3-N05（NOT_SUPPORTED 未交付节点正式关闭协议）
**仓库**：TensorPlatform
**分支**：agent/m34582
**日期**：2026-12-22

---

## 1. 案例介绍（物理背景 / 几何 / 参数）

### 1.1 背景

TensorPlatform 的能力台账（`artifacts/capability_ledger/capability_ledger.json`）是
21 项船舶总体性能能力的「单一真值」来源。其中 `ai.predict`（AI 预测）与
`methods.computation`（计算方法注册）两条条目自述 `NOT_SUPPORTED`、无任何证据、
无任何处置动作——它们就是能力台账里的**『僵尸』条目**：既没有被正式关闭，
也没有被恢复，永远躺在「不支持」状态里。

此前 m1682 报告已把这两条列为「下一轮平台侧清算对象」；本节点交付的正是
这个清算的**结构化协议**：评估 → 恢复/废弃判定 → 文档化 → 台账注销。

### 1.2 处理对象（参数表）

| 条目 | 域 | 自述等级 | 证据 | 处置前状态 |
|---|---|---|---|---|
| `ai.predict` | AI | NOT_SUPPORTED | 空 | 僵尸（无裁决） |
| `methods.computation` | 方法 | NOT_SUPPORTED | 空 | 僵尸（无裁决） |
| `test.inject.recoverable_no_consumer`（C4 负控注入） | 测试 | NOT_SUPPORTED | 空 | 合成（验证决策逻辑） |

### 1.3 协议四步

```
评估（三问） → 判定（可恢复/废弃） → 文档化（理由+证据+影响面） → 注销（closed）
```

---

## 2. 怎么做的（方法 / 流程 / 关键设置 / 工具链）

### 2.1 三问评估（机器可算）

对每条 NOT_SUPPORTED 条目做三问可行性/价值评估：

- **Q1 KPI 锚点**：能力 id 是否出现在任一 KPI 定义键里（`backend/api/kpi.py`、
  `backend/services/platform_kpi.py`、`tools/metrics/kpi_registry.json` 三处提取）。
  有 KPI 才值得恢复（价值）。
- **Q2 机器可算验收**：是否存在匹配该能力 `test_patterns` 的测试/基准文件
  （`config/capabilities.json` 的 test_patterns × `tests/` 目录扫描）。
  能机器验证才谈得上「修好」（可行性）。
- **Q3 消费者**：是否存在下游消费者（`config/capability_semantics.json` 的依赖边 +
  `backend/src` 引用扫描）。有人用才有恢复的必要（需求）。

### 2.2 判定逻辑

```
可恢复 = Q1 ∧ Q2 ∧ Q3
任一为否 → 正式废弃（理由码：ABANDON_NO_KPI / ABANDON_NO_ACCEPT / ABANDON_NO_CONSUMER）
```

C4 负控：『可恢复但无消费者』（Q1∧Q2 真、Q3 假）→ 必须判废弃（`ABANDON_NO_CONSUMER`）。

### 2.3 工具链

- `tools/capability_closure/protocol.py` —— 协议核心（纯函数，可离线复算）
- `tools/capability_closure/cli.py` —— `--run`（处理+落盘）/ `--apply`（写回主台账）/ `--verify`（自检）
- `tools/capability_closure/figures.py` —— 结果图（matplotlib）
- `tools/capability_closure/tests/test_closure_protocol.py` —— 11 项 pytest（C1-C4）

---

## 3. 计算结果（数字表，程序化注入）

### 3.1 三问评估与判定

| 条目 | Q1 KPI 锚点 | Q2 机器可算验收 | Q3 消费者 | 判定 | 理由码 |
|---|---|---|---|---|---|
| `ai.predict` | 否（0 命中） | 是（5 个测试文件） | 否（0 命中） | **abandoned** | ABANDON_NO_KPI |
| `methods.computation` | 否（0 命中） | 否（0 命中） | 是（2 个依赖方） | **abandoned** | ABANDON_NO_KPI |
| `test.inject.recoverable_no_consumer` | 是（1 命中） | 是（1 命中） | 否（0 命中） | **abandoned** | ABANDON_NO_CONSUMER |

### 3.2 证据链（每条 closed 记录）

- `ai.predict`：7 条证据（5 条 machine_accept 正证据 + 1 条 kpi_anchor_absent + 1 条 consumer_absent）
- `methods.computation`：3 条证据（1 条 consumer 正证据 + 1 条 kpi_anchor_absent + 1 条 machine_accept_absent）
- `test.inject.recoverable_no_consumer`：3 条证据（1 条 kpi_anchor + 1 条 machine_accept + 1 条 consumer_absent）

### 3.3 台账注销

主台账 `artifacts/capability_ledger/capability_ledger.json` 已更新：
`ai.predict` 与 `methods.computation` 各加 `closure` 字段（status=closed, decision=abandoned,
reason_code, reason, evidence, closed_at）。`claimed_level` 保持 `NOT_SUPPORTED`（证据等级不变），
`closure` 字段标记「已正式处理」。

---

## 4. 结果图

### 图 1：三问评估矩阵

![fig1](artifacts/capability_closure/fig1_assessment_matrix.png)

每条 NOT_SUPPORTED 条目的 Q1/Q2/Q3 命中情况（1=是，0=否）。可见：
`ai.predict` 与 `methods.computation` 均因 Q1（KPI 锚点）缺失而判废弃；
C4 注入条目因 Q3（消费者）缺失而判废弃——三问中任一为否即触发废弃。

### 图 2：判定与理由码分布

![fig2](artifacts/capability_closure/fig2_decision_distribution.png)

3 条全部判 `abandoned`；理由码分布：2× `ABANDON_NO_KPI`（真实条目）+ 1× `ABANDON_NO_CONSUMER`（C4 负控）。

---

## 5. 注意点（踩过的坑 / 局限 / 适用范围）

1. **KPI 锚点是主闸**：两条真实条目都因 Q1（无 KPI 锚点）判废弃——即使
   `ai.predict` 有 5 个测试文件（Q2=是）、`methods.computation` 有 2 个依赖方（Q3=是），
   只要没有 KPI 锚点就不值得恢复。这是「价值优先」的保守选择。
2. **消费者用「依赖边」作代理**：`depends_on` 表示「某能力依赖 X」，因此
   `depends_on:methods.computation` 意味着 methods.computation 被 calc.resistance /
   calc.stability 使用（有消费者）。这是合理的代理，但**不区分**「被依赖」与
   「主动消费」——若需更精确可引入显式消费者注册表。
3. **C4 注入是合成条目**：`test.inject.recoverable_no_consumer` 不是真实能力，
   只用于验证决策逻辑（Q3 缺失 → 判废弃）。它**不写回主台账**（`--apply` 只处理
   真实 NOT_SUPPORTED 条目）。
4. **`claimed_level` 不变**：关闭协议给条目加 `closure` 字段，但**不改变** `claimed_level`
   （仍是 NOT_SUPPORTED）。这是刻意的——`claimed_level` 是证据等级，`closure` 是
   处置状态；两者正交，避免破坏 `level_rank` 与审计。
5. **振动噪声域**：审计报告另指出「振动噪声/vibration-noise」域在线仍 NOT_SUPPORTED
   （端点未挂进主站）。这是**域覆盖缺口**（注册表无该域条目），不是本协议处理的
   能力条目——已作为相关发现记录，不混入本协议范围。

---

## 6. 误差判定

本节点是**协议/流程交付**（非物理量计算），无传统意义的「参考值」可对标。
误差判定改为**协议正确性**：

| 判据 | 结果 | 是否达标 |
|---|---|---|
| C1 评估覆盖（≥3 条进入流程） | 3 条（2 真实 + 1 C4 注入） | **是**（100%） |
| C2 判定可复现（同一条目两次一致） | 纯函数，11 项 pytest 全过 | **是**（100%） |
| C3 注销闭环（closed 100% 带理由+证据） | 3/3 条带理由码+证据链 | **是**（100%） |
| C4 负控（可恢复但无消费者 → 废弃） | 注入条目判 ABANDON_NO_CONSUMER | **是**（100%） |

**显式回答**：本节点无物理量基准，故不适用「<3%」误差门；协议正确性四判据
全部 100% 通过（pytest 11/11 + CLI 自检 C1-C4 全过）。若后续要把本协议接入
CI 门（每次 PR 复算 NOT_SUPPORTED 关闭状态），可把「closed 条目数 / 总 NOT_SUPPORTED
条目数」作为覆盖率 KPI 纳入平台 KPI 注册表——这是本协议的**可复用延伸**。
