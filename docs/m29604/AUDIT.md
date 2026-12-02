# m29604 — m29561（KPI-TOOLS-5）交差审计

审计单 m29604（board-audit），对象 m29561（KPI-TOOLS-5 返修轮3，succeeded）。非重做，独立核验。

## 裁定：L4（verdict id 1103 已落 tensor_maturity_verdicts，gate 异步裁定）

## 三件套核验（全部独立执行，不预设信任自述）

| 判据 | 结果 |
|---|---|
| run_artifacts | 11 文件在树（docs 下 m29561 每单独享路径，stamp 20261202T211809Z），manifest.json 逐工件 sha256 |
| benchmark ref vs got | 27 算例：11 相对项全 <3%（max rel_err 2.827e-16），10 绝对项全过容差，6 unscored（无外部参考，不变式判） |
| repro_cmd 可执行 | 审计树独立复跑 rc 0，verdict PASS，REAL 10/5，27/27 不变式 |
| 独立复跑 vs 入库工件 | 新 benchmark.json 与入库版 27 行 × 6 字段 0 差异（bit-identical） |
| 测试 | 4 文件 68 passed in 4.71s（审计树实跑） |
| 集成 | backend 主入口 router 挂载 + API + service 三指针逐行核实；复跑 4 端点全 200 |
| 规格钉死 | classes.json sha256 前缀 3eebbef6 与 manifest.json 一致 |
| 报告 | tensor_reports id 26768，六段 6/6 齐全 |

## 基准裁判说明

`SELECT case_name,metric,tolerance FROM tensor_benchmark_cases WHERE anchor_slug='KPI-TOOLS-5'` → **0 行**（该锚点未登记 DB 基准行）。
裁判基准改用：规格文件闭式参考（π/H10/Σi²/FTC 恒等式，sha256 钉死）+ 独立复跑 bit-identical 对照。
**建议后续单把 27 算例登记进 tensor_benchmark_cases 补齐机器裁判面。**

## 判级理由

- L2：10 impl 文件（113-548 行非占位）+ entry + 11 工件 ✓
- L3：集成真调用（主入口挂载行 + 复跑 integration True）✓
- L4：完整算例 + 误差分析 + 可复现（独立复跑 bit-identical）✓
- 非科研工程成果，不升 L5。

## 产物

- verdict：tensor_maturity_verdicts id 1103（repo=TensorPlatform, scope=m29561 KPI-TOOLS-5, level=4, verdict_by=board-audit）
- 报告：tensor_reports id 26791（六段 + 审计对比图）
- 图：docs/m29604/audit_committed_vs_rerun.png（A 入库 vs 复跑逐算例误差 0 差异；B 覆盖 10/5）
