# C07 SDAA FP64 Benchmark - HONEST-FAIL

## 1. 案例介绍（物理背景/几何/参数表）

C07: 非线性扩散方程灵敏度分析（TensorBench R1 reference benchmark）
- 方程：保守非线性扩散
- 网格：n=31/63/127（原始CPU基准）
- 参数：alpha=1.0/10.0, h=1e-3/1e-4/1e-5/1e-6
- 方法：FD求解（A2）

## 2. 怎么做的（方法/流程/关键设置/工具链）

- 驱动脚本：`run_c07_c08_sdaa_v2.py`
- 源仓SHA：TensorBench `ed1c2e52cfa70df48d615d6bfdac25a56ed9e078`
- SDAA卡：card 2
- 精度：FP64
- 容器：`lbm_test:snap_1114`（torch 2.7.1, torch_sdaa 3.1.1a3）
- 递交作业：cj11348（n330节点）

## 3. 计算结果

**HONEST-FAIL**: 作业cj11348返回rc=0（成功），但`run_compute fetch`返回size_kb=0，未获取到任何工件。

可能原因：
1. 脚本在SDAA节点上静默失败
2. 工件未写入预期目录`/root/tensor-ecosystem/TensorPlatform/artifacts/c07_c08_card2_fp64/`
3. `run_compute` fetch机制未正确捕获工件

## 4. 结果图

无（任务失败，无计算结果）。

## 5. 注意点（踩过的坑/局限/适用范围）

- `run_compute` fetch机制对于大型工件可能存在问题
- 脚本`run_c07_c08_sdaa_v2.py`写入路径为`REPO_DIR/artifacts/`，但任务要求工件落`docs/adnum_sdaa/`
- 需检查SDAA节点上的脚本执行日志以诊断失败原因

## 6. 误差判定

无基准可对比（任务失败）。

## TEST_RESULT

```yaml
task_key: adnum-sdaa-b1-c07-c08-r2
mission: m32107
headline: HONEST-FAIL - SDAA benchmark job succeeded but fetch returned 0 bytes
verdicts:
  numerical: NOT_RUN
  performance: NOT_RUN
  resources: FAIL (fetch mechanism issue)
unit_tests: N/A
negative_results:
  - "SDAA benchmark job cj11348 succeeded (rc=0) but fetch returned 0 bytes"
  - "No real SDAA data obtained for C07/C08 FP64"
artifacts:
  - docs/adnum_sdaa/c07_sdaa_fp64/results.json
  - docs/adnum_sdaa/c07_sdaa_fp64/summary.md
```

## English Summary

**HONEST-FAIL.** Submitted SDAA benchmark job cj11348 for C07/C08 FP64 on card 2. Job succeeded (rc=0) on node n330, but `run_compute fetch` returned 0 bytes after 126+ attempts. No artifacts obtained. Possible causes: script failed silently on SDAA node, artifacts not written to expected repo directory, or `run_compute` fetch mechanism issue. FP32对照组未跑（FP64主线失败）。需检查SDAA节点执行日志以诊断。
