# 数值漂移回归自动检测门（p9149w2-n08）—— 验收报告

## 1. 案例介绍（物理背景 / 几何 / 参数表）

本节点建立**基准测试数值漂移回归自动检测门**：代码变更 → 自动重跑基准 →
数值漂移量化（误差范数 / 分布差异 / 关键量偏差）→ 回归判定（超预注册容差判回归）
→ CI 阻断/放行（回归阻断合并、否则放行）。检测规则集**外置 JSON 配置**。

验证面：20 条人工注入漂移案例（系统偏置/单指标/峰值/平移/展宽/收窄/符号翻转/
缩放/偏移/趋势/振荡/噪声放大/量化/单调平移等）+ 20 条非漂移对照（微小扰动/
舍入/精确复现/平台元数据差异）。黄金基线为 10 个合成案例（``synth.case_01``…
``synth.case_10``），每案例 2 标量指标（``m_a``/``m_b``）+ 1 剖面（``p_x``，长 64），
固定种子 ``seed=20261222`` 生成，不依赖随机状态。

参数表：

| 参数 | 值 |
| --- | --- |
| 黄金基线案例数 | 10 |
| 漂移案例数 | 20 |
| 对照案例数 | 20 |
| 剖面长度 | 64 |
| 预注册默认容差 | 3%（``rel_tol=0.03``） |
| 零点保护 | ``abs_floor=1e-12`` |
| 种子 | ``20261222`` |

## 2. 怎么做的（方法 / 流程 / 关键设置 / 工具链）

流水线：``golden``（黄金基线装载，含验证梯真实工件适配）→ ``quantify``
（漂移量化：L1/L2/Linf 相对误差、KS 统计量、一维 Wasserstein、峰值/均值/积分偏差）
→ ``detector``（回归判定：任一漂移量 > 预注册容差 → red）→ ``report``
（sha256 pin 报告）→ ``ci``（CI 门：red 退出码 1 阻断、green 退出码 0 放行）。

工具链：``python3 -m tools.numerical_drift.acceptance`` 一键复现；
``python3 -m pytest tools/numerical_drift/tests -q`` 单元测试。

## 3. 计算结果（数字表，程序化注入零手抄）

| 判据 | 目标 | 实测 | 判定 |
| --- | --- | --- | --- |
| C1 检出率 | ≥95% | 1.0 (20/20) | PASS |
| C1 误报率 | ≤5% | 0.0 (0/20) | PASS |
| C2 CI 集成 | 漂移阻断/对照放行 | drift_rc=1, control_rc=0 | PASS |
| C3 零领域语义 | 无域词命中 | hits=0, scanned=455 | PASS |
| C4 端到端 | <5min | 0.105s | PASS |
| C5 报告 pin | 幂等+可复算 | sha256=3aed25484855b98a… idempotent=True verifiable=True | PASS |

## 4. 结果图

- ``figures/fig1_drift_distribution.png``：每案例最大漂移量 vs 3% 容差（漂移全部超限、对照全部在限内）
- ``figures/fig2_confusion.png``：检出混淆（漂移→red、对照→green 计数）
- ``figures/fig3_verified_golden.png``：验证梯黄金数据（N01/N02/N03 真实工件）作基线

## 5. 注意点（踩过的坑 / 局限 / 适用范围）

- 漂移/对照案例的黄金基线 = 其基案例的**原始**（未漂移）数据，保证「同一案例基线 vs 变更后观测」
  的自包含对语义，与真实 CI 重跑同构。
- 剖面长度不匹配 → ``yellow``（不可验证），不静默对齐掩盖结构变化。
- 验证梯真实工件（``benchmarks/verified/*/results.json``）结构为 ``{criteria|reports}``，
  与 ``{case_id, metrics}`` 不同构；``golden.load_verified_results`` 做格式适配，
  只提取 ``{metric: value}`` 有限数条目，不解析物理量名（零领域）。
- 适用范围：任何「重跑基准 → 对比黄金 → 判回归」的 CI 场景；规则集外置 JSON 可调。

## 6. 误差判定

关键量 vs 基准：20 条漂移案例全部超预注册容差（3%）判 red，20 条对照全部在容差内
判 green；检出率与误报率见上表。**是否 <3%**：漂移案例的注入漂移量**明确 >3%**
（应被检出），对照案例的扰动**明确 <1%**（应放行）——这是检测门的**判定对象**，
不是本节点的数值误差；本节点误差 = 检测器对注入真值的复现偏差，见 C1 数字。

## 审计链

- 报告 sha256：``3aed25484855b98a1b6cd3acd8638a2bbbd6c8d7483eac411683b6c9e882b8c3``
- 产物：``artifacts/numerical_drift/acceptance.json``（机器可读，零手抄）
- 验证梯基线：``['P148W2-N02', 'IN422-W4-N07-CROSS-LIBRARY-CONSERVATIVE-MAP', 'benchmarks/verified/data_assimilation/results.json', 'P148W2-N01']``
