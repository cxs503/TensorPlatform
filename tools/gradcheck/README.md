# gradcheck — 跨仓共用梯度验证测试包（autodiff 波3 · S1）

七仓（TensorLBM/FVM/FEM/BEM/DEM/SPH/DG + TensorPhysics）共用的一套
autograd 梯度对照基建。零领域语义：包内只有「标量函数 × 一维参数向量」
的通用线性代数概念；测试夹具全部合成（synthetic）；域算例一律经
case-spec JSON（数据，不是代码）注入。

## 验收口径（synthesis.md 第 5 节）

> autograd 梯度对中心有限差分的**相对误差**，fp64，阈值 1e-6（case spec
> 可覆盖）。

同时恒报**绝对误差**（陷阱 2：近零梯度下严格相对误差病态）。

## 组成

| 文件 | 内容 |
|---|---|
| `core.py` | `gradcheck`（autograd vs 中心 FD）、`central_fd`、`step_convergence`（步长收敛表，含局部收敛阶）、robust/strict 两种相对误差 |
| `traps.py` | 第 4 节五陷阱检查：1 机构化约束（算子条件数）、2 近零梯度（绝对误差 vs FD 底）、3 物理正确零梯度（对称/不变性，支持分量掩码）、4 FD 舍入底（步长表 V 形定位最优 h）、5 fp32 几何参数（必须 fp64） |
| `synthetic.py` | 合成夹具：二次型、线性求解、饱和响应（部分零梯度）、链算子（良态/机构两态）、非线性响应（V 形步长表） |
| `cases.py` / `cli.py` | case-spec JSON 加载与执行；CLI |
| `cases/*.json` | 六个合成 case spec（自证用） |
| `integrations/*.json` | 各仓接入 case spec（数据文件；域内容经此注入，不进包代码） |

## 用法

```bash
# 自证（合成套件，无外部依赖）
PYTHONPATH=tools python3 -m gradcheck selftest

# 跑 case spec（退出码 0 当且仅当全部通过预声明阈值）
PYTHONPATH=tools python3 -m gradcheck run --dir tools/gradcheck/cases -o results.json
PYTHONPATH=tools python3 -m gradcheck run integrations/<repo>_case.json -o results.json
```

Python API：

```python
from gradcheck import gradcheck, step_convergence, run_all_traps
res = gradcheck(f, x0, h=1e-5, threshold=1e-6, name="my_case")
rows = step_convergence(f, x0, h_list=[1e-3, 1e-4, 1e-5, 1e-6, 1e-7])
findings = run_all_traps(ad_grad, fd_grad, rows, dtype=torch.float64,
                         operator=K, abs_floor=min(r.abs_err for r in rows))
```

## 各仓接入指南（每仓 1 例）

1. 在本仓 `tests/` 下加一个测试文件，`sys.path` 指向 TensorPlatform 的
   `tools/`（或把本包 vendor 进本仓 `tests/`），调用 `gradcheck`。
2. 选一个**良态**（非机构）小算例，fp64，参数 < 20 维，CPU 秒级。
3. 目标函数必须返回带 `grad_fn` 的标量张量（I3 可微度量契约）。
4. 预声明阈值 1e-6；若梯度近零，以绝对误差 + 步长表为判据（陷阱 2/4）。
5. 把 case spec 放进本包 `integrations/`（数据文件），CI 里跑
   `python -m gradcheck run integrations/<本仓>.json`。

接入状态（2026-12-06，m30438）：

| 仓 | case | 相对误差（fp64） | 状态 |
|---|---|---|---|
| TensorPlatform（自证） | 6 合成例 | 2.9e-12 .. 3.3e-10 | PASS |
| TensorFEM | SIMP 柔度对密度敏感度（8×4 Q4，整左缘固支） | 4.45e-08 | PASS |
| TensorLBM | 12 步 BGK 剪切波 rollout dLoss/dtau（32×32，fp64） | 8.39e-14 | PASS |
| 其余五仓 | 待各仓自接（S2-S6 单） | — | — |

接入证据：artifacts 目录 m30438 子目录 integration_results.json（含两仓
HEAD 短号溯源）；复跑命令见该目录 run_integration.py 头部注释。

## 五陷阱速查（synthesis.md 第 4 节）

1. **机构化约束**：对照算例必须是良态约束；`trap1_mechanism` 用算子条件数
   （阈值 1e6）预检。
2. **近零梯度**：严格相对误差病态；恒报绝对误差，与 FD 底（步长表最小
   绝对误差）比。
3. **物理正确零梯度**：对称/不变性导致的精确零梯度是 PASS 不是 FAIL；
   `trap3_zero_grad` 支持整向量或分量掩码声明。
4. **FD 步长与舍入底**：步长表 1e-3..1e-7 扫一遍；V 形最低点=最优 h，
   右支=舍入底。
5. **fp32 与几何参数**：几何/学习参数必须 fp64 对照；`trap5_dtype` 硬拦。
