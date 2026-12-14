# ADNUM-SDAA FP32 全规模对照组 — 摘要（m32111）

**锚点**: adnum-sdaa-fp32-done-c03-c12-c13-c14-c15
**总任务**: cxs503/TensorPlatform#1405（12-14 补派：真实太初卡 SDAA 实测补齐 + FP32 全规模对照组）
**日期**: 2026-12-14
**Headline**: **HONEST-FAIL（部分完成）** —— C12 FP32 真实 SDAA 全规模对照组 DONE（6/7 臂 × 7 档实测，
A0 全档 ERROR 如实记负面结果）；C03/C13/C14/C15 的 FP32 组本单**未跑**（阻塞项与执行计划已落盘，
不粉饰、不伪造）。

## 三项独立裁决（C12，本单唯一实测案）

| 裁决 | 结论 | 实证 |
|---|---|---|
| **数值** | PASS（可跑臂）/ 负面结果（A0） | FP32 dtype 验证 ok（输入/输出均 float32，无静默升精度）；A1opt 误差 ~7e-08、A2(FD) ~3e-03、A3/A4/A5 ~1e-07（vs 同 dtype A1o，FP32 舍入量级）；**A0 全档 ERROR**（形状断言，dtype 无关，留专项排查） |
| **性能** | PASS（真实数据） | 同卡同 SHA 同规模同方法；FP32 普遍快于 FP64（A1o 16384 档 27.3×）；**关键发现：FP32 下 AD/A1opt 比值系统性升高、AD 反超解析基线的临界规模右移**（bgk A4：~4096→~262144；A5：~1024–4096→~65536–262144） |
| **资源** | PASS | 卡锁（card 2）+ 隔离容器 + trap 必然清场；单命令 809s < 19min 限；增量落盘（超时也不丢数据）；未 kill/重启任何生产服务 |

## 本单实际交付（全部机器生成，零手抄）

1. **C12 FP32 真实 SDAA 全规模实测**（`docs/adnum_sdaa/fp32_control/c12_c12fp32c/`）：
   - `results_fp32.json`（dtype=float32，complete=true，elapsed 809.5s）
   - `timings_fp32.csv`、`device_info_fp32.txt`、`run.log`
   - 覆盖：bgk+mrt × 7 档（32…262144）× 7 方法；A1o/A1opt/A2/A4/A5 全档 RUN，
     A3 在 32/256/1024/4096 RUN、16384/65536/262144 NOT_RUN（逐单元循环不可行，
     与 FP64 主线同口径），A0 全档 ERROR（负面结果）。
2. **FP64 vs FP32 同卡对比表**（`fp32_control/c12_fp64_vs_fp32.md`，机器注入）：
   每方法每档 FP64 耗时 / FP32 耗时 / FP64÷FP32 倍数 / 各自 AD/A1opt 比 / FP32 数值误差；
   并回答「FP32 下 AD 相对公平解析基线 A1opt 的比值是否变化、反转临界规模是否移动」
   —— **比值变化（AD 相对变慢）、临界规模右移（64×）**，附物理解释。
3. **C12 summary.md 追加 FP32 组**（`opt_study/phase1_c12_c14/c12/summary.md`，只追加不覆盖）。
4. **可复用 FP32 SDAA 基础设施**（`fp32_control/`）：
   - `sdaa_fp32_driver.py`（99 宿主机通道 stage/launch/poll/fetch，只读 git archive 检出，卡锁+必然清理）
   - `hostcmd_fp32.sh`（原子卡锁、19min 硬超时、trap 清场）
   - `run_c12_fp32.py`（同 SHA 同规模同方法，dtype=float32，≥7 同步样本，增量落盘，A3 有界）
   - `gen_c12_comparison.py`（对比表生成器）
5. **全案缺口分析 + 执行计划**（`fp32_control/GAP_ANALYSIS_AND_PLAN.md`）。
6. **C13/C15 工件归入本工作树**（`git checkout 3975f7e94/0a5b96d0d -- docs/adnum_sdaa/c13_lbm_bfl|c15_dem_bond`）。

## 未完成部分（如实声明，不粉饰）

| 案 | FP32 状态 | 阻塞项（已实证） |
|---|---|---|
| C03 | 未跑 | 驱动依赖 `tensorfem.neo_hookean_tangent`，该文件**不在当前 TensorFEM main**，且 FP64 工件**未记录 pinned SHA**（证据链缺口）；需先 `git log --all -- <file>` 定位 SHA |
| C13 | 未跑（缺 262144 档） | 工件已归树；缺 local_operator 262144 档（fp64/fp32 均缺）；需扩 `sdaa_c13_driver.py` 规模元组补跑 |
| C14 | 未跑 | 需仿 C12 写 C14 FP32 驱动（Hertz pair 内核，原模块 FP64 合同，FP32 为对照须标注非验收口径） |
| C15 | 未跑（原 SKIPPED） | 工件已归树；**`BondEventModel._check()` 硬编码要求 float64**（原 SKIPPED 根因）；补 FP32 须写 SDAA 适配版放宽 dtype 检查 |

## 关键科学结论（C12，数据实证）

**FP32 不能外推 FP64 的 AD 结论**：FP64 下「AD 在 ≥4096 反超解析基线 A1opt」在 FP32 下不成立——
FP32 使解析基线（纯 elementwise/GEMM）吃满 ~20× 算力红利，而 AD 臂的固定开销（kernel 启动/图/同步）
不随 dtype 缩小，故 AD 相对优势被稀释，**反超临界规模右移 64×**（A4：~4096→~262144；A5：~1024–4096→
~65536–262144）。**任何「FP32 下 AD 更快」的结论必须按 dtype 分别给出临界规模，不得跨 dtype 外推。**

## 纪律遵守

- 真实 SDAA 卡（99 宿主机 `/dev/tcaicard2`，隔离容器 `lbm_test:snap_1114`），**无 CPU/模拟器冒充**。
- FP32 单独成组（dtype=float32 字段），**未顶替 FP64 验收**。
- 未放宽任何收敛阈值；A0 ERROR / A3 NOT_RUN 如实记负面结果，未删数据。
- 只读检出固定 SHA（`git archive`），源仓零修改。
- 未 kill/重启生产服务；未装常驻进程；未调 GitHub 写接口；未打印口令/密钥/内网 IP。
- 改动只落当前工作树（`docs/adnum_sdaa/`），由现有推送线开 PR。

## TEST_RESULT

```yaml
task_key: adnum-sdaa-fp32-done-c03-c12-c13-c14-c15
mission: m32111
headline: HONEST-FAIL   # 部分完成：C12 DONE，C03/C13/C14/C15 未跑
verdicts:
  numerical: "C12 PASS（可跑臂，FP32 舍入量级误差）+ A0 全档 ERROR 负面结果"
  performance: "C12 PASS（真实数据；关键发现：FP32 下 AD/A1opt 比值升高、反超临界规模右移 64×）"
  resources: "C12 PASS（卡锁/隔离容器/必然清理/809s<19min/增量落盘）"
completed:
  - "C12 FP32 真实 SDAA 全规模实测（6/7 臂 × 7 档 × 2 kind）"
  - "C12 FP64 vs FP32 同卡对比表 + AD 反超临界规模移动分析"
  - "可复用 FP32 SDAA 基础设施（driver/hostcmd/对比生成器）"
  - "全案缺口分析 + 执行计划"
  - "C13/C15 工件归入本工作树"
not_completed:
  - "C03 FP32（SHA 未记录 + 源文件不在 main）"
  - "C13 FP32 262144 缺档"
  - "C14 FP32（驱动待写）"
  - "C15 FP32（_check 硬编码 float64，需 SDAA 适配版）"
negative_results:
  - "C12 A0（collision_map）FP32 全档 ERROR：形状断言（dtype 无关），留专项排查"
  - "C12 A3 FP32 大档（≥16384）NOT_RUN：逐单元 jacrev 循环不可行（超时实证）"
artifacts:
  - docs/adnum_sdaa/fp32_control/c12_c12fp32c/results_fp32.json
  - docs/adnum_sdaa/fp32_control/c12_c12fp32c/timings_fp32.csv
  - docs/adnum_sdaa/fp32_control/c12_fp64_vs_fp32.md
  - docs/adnum_sdaa/fp32_control/run_c12_fp32.py
  - docs/adnum_sdaa/fp32_control/sdaa_fp32_driver.py
  - docs/adnum_sdaa/fp32_control/hostcmd_fp32.sh
  - docs/adnum_sdaa/fp32_control/gen_c12_comparison.py
  - docs/adnum_sdaa/fp32_control/GAP_ANALYSIS_AND_PLAN.md
  - docs/adnum_sdaa/opt_study/phase1_c12_c14/c12/summary.md  # 追加 FP32 组
```
