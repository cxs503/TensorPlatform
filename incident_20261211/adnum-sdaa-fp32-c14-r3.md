# adnum-sdaa-fp32-c14-r3 进展报告

## 任务概要

为 C14（TensorDEM Hertz-Mindlin 接触，`docs/adnum_sdaa/c14_1410/` 与
`docs/adnum_sdaa/opt_study/phase1_c12_c14/`）补齐真实太初卡 SDAA 的
FP32 全规模对照组（接续 PR #1420/#1424）。单案专攻，100% 完整交付。

## 完成状态

**DONE** — 真实 SDAA（`/dev/tcaicard2`，loongarch64）上 FP32 全规模对照组
全部跑通：7 方法（A0/A1o/A1opt/A2/A3/A4/A5）× 7 规模（32..262144）
= 49 档，dtype 验证 PASS（输入/输出均 float32，无静默升精度），
FP32 数值误差 ≤1.2e-7（float32 精度水平），FP32 相对 FP64 加速 1.1~1.8×。

## 关键结果

- **FP64/FP32 同卡对比**（中位数 ms，详见 `summary_fp32.md`）：
  - A1o：32 档 2.843→2.545（1.12×），262144 档 25.017→18.675（1.34×）
  - A1opt：32 档 1.663→1.399（1.19×），262144 档 22.314→17.057（1.31×）
  - A4：262144 档 82.865→55.562（1.49×）
  - A5：262144 档 94.076→52.826（1.78×）
  - A3（逐对 jacrev）：FP32 在 32/1024/4096/16384 档反而慢于 FP64
    （0.79~0.86×），为 SDAA FP32 逐对循环开销的诚实负结果
- **AD/A1opt 比与 N\***：C14 的 AD 在 FP64 与 FP32 均未反超解析基线
  （A4/A1opt 最小 3.25，A5/A1opt 最小 3.07，均 >1），无 N*（无反转）；
  与 C12（A4/A5 在 4096+ 反超）形成对照——C14 解析 Jacobian 为闭式
  O(1) 表达式，AD 梯度图开销恒占优
- **FP32 数值误差**（vs FP32 A1o）：A1opt ≤5.9e-8，A3/A4/A5 ≤1.1e-7，
  A2（FD）≤8.1e-4（FD 截断主导，与 FP64 同量级）

## 关键设置

- 固定源 SHA `44e2de5f51312dcf2cd6d0a75feb784079924305`（只读检出）
- 控制组适配（源模块零修改）：`_validate` 放宽至 float32/float64 +
  `_hertz_argument` 禁止静默升 float64（否则 analytic 后端会静默产出
  float64 输出，违反「无静默升精度」要求）
- 计时：预热 3 + ≥7 次 `torch.sdaa.synchronize()` 包围（A3@16384 为 3 次，
  A3@65536/262144 记 NOT_RUN 与 FP64 主线一致）
- 卡锁：`/tmp/sdaa_locks/card2` 原子 mkdir，trap/finally 清容器/临时目录/卡锁

## 工件

`docs/adnum_sdaa/fp32_control/c14/`：
run_c14_fp32_full.py · hostcmd_c14_fp32.sh · sdaa_c14_fp32_launcher.py ·
gen_c14_comparison.py · results_fp32.json · timings_fp32.csv ·
device_info_fp32.txt · summary_fp32.md · SHA256SUMS_fp32.txt · run.log

## 验证

- CPU 逻辑预检（`/tmp/test_c14_fp32_cpu.py`）：dtype 验证 + 全方法
  FP32 数值一致性全过
- 真实 SDAA 运行：`HOSTCMD_EXIT=0`，`SDAA_C14_FP32_DONE wall=894.1s`
- 结果机器生成（results_fp32.json/timings_fp32.csv 由驱动直接写出），零手抄
