# C07 SDAA FP32 Benchmark - NOT_RUN

## 1. 案例介绍（物理背景/几何/参数表）

C07: 非线性扩散方程灵敏度分析（TensorBench R1 reference benchmark）
- 方程：保守非线性扩散
- 网格：n=31/63/127（原始CPU基准）
- 参数：alpha=1.0/10.0, h=1e-3/1e-4/1e-5/1e-6
- 方法：FD求解（A2）

## 2. 怎么做的（方法/流程/关键设置/工具链）

- FP32对照组未跑（FP64主线失败）

## 3. 计算结果

**NOT_RUN**: FP64主线失败（HONEST-FAIL），FP32对照组未跑。

## 4. 结果图

无（任务未执行）。

## 5. 注意点（踩过的坑/局限/适用范围）

- FP32对照组需在FP64主线成功后运行
- 需先解决FP64主线失败问题

## 6. 误差判定

无基准可对比（任务未执行）。

## TEST_RESULT

```yaml
task_key: adnum-sdaa-b1-c07-c08-r2
mission: m32107
headline: NOT_RUN - FP32对照组未跑（FP64主线失败）
verdicts:
  numerical: NOT_RUN
  performance: NOT_RUN
  resources: NOT_RUN
unit_tests: N/A
negative_results:
  - "FP32对照组未跑（FP64主线失败）"
artifacts:
  - docs/adnum_sdaa/c07_sdaa_fp32/results.json
  - docs/adnum_sdaa/c07_sdaa_fp32/summary.md
```

## English Summary

**NOT_RUN.** FP32对照组未跑（FP64主线失败）。需先解决FP64主线失败问题。
