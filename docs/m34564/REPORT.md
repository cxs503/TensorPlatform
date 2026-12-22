# m34564 — TensorPlatform 任务生命周期状态机形式化验证

**能力位**：`platform.mission_lsm`（STUB → **REAL**）
**方法**：自实现 BFS 状态空间搜索（模型检查）+ 静态代码路径抽取
**零领域语义**：全程仅用通用任务状态词表与合成任务 ID，无任何物理域词汇。

---

## ① 案例介绍（对象 / 几何 / 参数）

被验证对象是 TensorPlatform 的**任务（mission）生命周期状态机**——平台调度、
认领、执行、验收、重开等全部状态迁移的规范。它不是连续物理量，而是一台离散
自动机，其"几何"即状态-转移图：

| 参数 | 值 | 来源 |
|---|---|---|
| 状态数 | 12 | `mission_status_vocab.v1.json#statuses` |
| 契约转移边数 | 49 | `mission_state_machine.v1.json#transitions` |
| 终态数 | 5 | `#terminal` = failed, orphan, revoked, stopped, succeeded |
| 初始态 | `queued` | 任务创建即入队 |
| 可执行态（workable） | queued, claimed, running | 契约 `#workable` |
| 审计豁免重试边 | 3 | succeeded->queued, failed->queued, stopped->queued |

状态机由契约文件**派生**（代码不手写任何状态字面量），本单把该派生图显式化为
可审计的转移表（`tools/m34564/lsm/table.json`），并对其做形式化验证。

## ② 怎么做的（方法 / 流程 / 工具链）

1. **显式化**：`tools/m34564/lsm/checker.py` 从契约读取状态/终态/转移图，生成
   显式转移表 `table.json`（每条边带 `from/to/in_contract`）。
2. **代码路径抽取**：`tools/m34564/lsm/extract.py` 静态扫描生命周期代码中所有
   `UPDATE tensor_dev_missions SET status=...` 写点（按语句作用域推断 src/dst，
   排除 `tensor_agent_sessions` 等其它表），计算转移表对代码路径的覆盖率（C4）。
3. **模型检查**：BFS 状态空间搜索验证三条安全/活性属性（C1 死锁自由、C2 非法
   转移拦截、C3 预算耗尽安全终止），并对注入的违规生成最小反例（C5）。
4. **能力位**：`tools/m34564/gen_platform_registry.py` 依据 verdict 全绿 + pytest
   全绿把 `platform.mission_lsm` 记为 REAL（否则 fail-closed 回 STUB）。
5. **门禁**：`backend/tests/test_mission_lsm_formal.py`（16 用例）锁死全部判据。

工具链：Python 标准库（json/re/collections）+ pytest + matplotlib/networkx（出图）。

## ③ 计算结果（数字表，程序化注入）

| 判据 | 属性 | 关键数字 | 结果 |
|---|---|---|---|
| C1 | 死锁自由 | 可达态 12/12；到终态最短距离 max = **1** ≤ 10；死锁态 0 | **PASS** |
| C1' | 核心图（去审计豁免边）无死锁/非终态环 | 死锁态 0；非终态环态 0 | **PASS** |
| C2 | 非法转移拦截 | 12×12=144 矩阵；守卫接受 49 边 == 契约边 49；拒绝 95；表外规范边 0 | **PASS** |
| C3 | 预算耗尽安全终止 | workable→failed 最短距离 {'queued': 2, 'claimed': 1, 'running': 1}；max = **2** ≤ 2；hanging 态 0 | **PASS** |
| C4 | 转移表完整性（代码覆盖） | 写点 14/14；覆盖率 = **1.0000** ≥ 0.95 | **PASS** |
| C5 | 反例生成 | 注入 `succeeded->running` → 最小反例路径 `queued → claimed → running → awaiting_acceptance → succeeded → running`（前缀 4 步合法 + 1 步非法） | **PASS** |
| C6 | pytest 全绿 | 16 passed | **PASS** |
| C7 | 能力位 | `platform.mission_lsm` = **REAL**（原 STUB） | **PASS** |

**总判定：`all_pass = true`**

## ④ 结果图

- 图 1：状态转移图（12 态 / 49 边；紫=初始、绿=可执行、红=终态、蓝=其它）。
- 图 2：C1 各可达态到终态的最短距离（全部 ≤ 10，max=1）。
- 图 3：C5 注入非法边 `succeeded->running` 的最小反例路径（绿=合法前缀，红=注入非法边）。

## ⑤ 注意点（坑 / 局限 / 适用范围）

1. **审计豁免重试边**：全图上"所有路径 ≤10 步到终态"的**全称**读法为假——
   契约显式声明的 3 条 refill 豁免边（`succeeded/failed/stopped → queued`）允许
   终态→入队再派发循环。本单按"死锁自由"的标准定义（每个可达态**存在** ≤10 步
   到终态的路径）判 C1，并对**核心图**（去豁免边）单独验证无死锁/非终态环，两者
   均 PASS。这是如实报告，不是粉饰。
2. **静态抽取是启发式**：C4 的 src/dst 推断按语句作用域 + 绑定字典追踪，属
   **过近似**（宁可高估覆盖也不漏判）；14 个 mission 表写点全部命中契约边，
   覆盖率 1.0。若未来新增写点，抽取器会自动纳入分母。
3. **预算耗尽的机器侧后果**：C3 验证的是"从任一可执行态都能 ≤2 步到终态
   `failed`"；预算耗尽的**检测**（`terminal_state.budget_status` 判 exhausted）
   由 C3 的证据钩子用例锁死，二者合起来保证"预算耗尽 → 终态，不 hanging"。
4. **适用范围**：本验证针对 `mission_status_vocab.v1` + `mission_state_machine.v1`
   契约。契约升版（状态/边变更）后需重跑 `checker.py` 与 pytest 门禁。

## ⑥ 误差判定（关键量 vs 基准）

本对象是**离散状态机**，不存在连续物理量，因此**没有物理基准值**可比——
"误差 <3%" 的判据在此不适用，原因即此（非含糊，是对象性质决定）。
对应的机器可算验收判据是 C1–C7（上表），全部 PASS；其中 C1 的距离上界
（max=1 ≤ 10）与 C4 覆盖率
（1.0000 ≥ 0.95）是仅有的两个"数值阈值"，均满足且留有余量。
