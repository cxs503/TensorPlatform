# 物理常量与单位的单一真源成熟化：跨12仓常量漂移审计+量纲类型化出口

## 1. 案例介绍

### 1.1 物理背景
在船舶总体性能计算中，物理常量（如重力加速度、水的密度、粘度等）的取值直接影响计算结果的准确性。当前各仓库（TensorLBM, TensorFVM, TensorFEM, TensorBEM等）中存在大量硬编码的物理常量字面量，导致：
- **常量漂移**：不同仓库使用不同精度的常量值
- **维护困难**：更新常量需要修改多处代码
- **量纲不一致**：缺少统一的量纲类型化支持

### 1.2 目标
建立跨12仓唯一的物理常量与单位注册表（Single Source of Truth, SSOT），并提供：
- YAML单一真源（名/符号/数值/SI单位/不确定度/来源CODATA-ITTC-规范条号+sha256）
- Python常量模块与JSON快照生成
- AST级扫描12仓源码，识别疑似物理常量字面量漂移
- 量纲类型化出口供pint/dim-check消费
- CI门禁「新增未注册常量=0」

## 2. 方法

### 2.1 架构设计
```
tools/physics_constants/
├── constants.yaml      # YAML单一真源
├── constants.json      # JSON快照（含sha256）
├── constants.py        # 生成的Python常量模块
├── generate.py         # 生成器
├── scan_drift.py       # AST漂移扫描器
├── ci_gate.py          # CI门禁脚本
└── __init__.py
```

### 2.2 YAML SSOT格式
```yaml
constants:
  standard_gravity:
    symbol: "g"
    value: 9.80665
    unit: "m/s^2"
    uncertainty: 0.0
    source: "ITTC / CODATA"
    sha256: "..."
```

### 2.3 生成器
- 读取YAML，计算SHA256
- 生成Python模块（含dataclass定义和pint UnitRegistry）
- 生成JSON快照（含sha256和所有常量）

### 2.4 漂移扫描器
- 使用Python AST模块解析.py文件
- 提取所有float字面量
- 与SSOT常量比较相对偏差
- 分级：
  - ≤1e-12: CONSISTENT（一致）
  - (1e-12, 1e-3): APPROXIMATE（近似）
  - ≥1e-3: DRIFT（漂移）

### 2.5 CI门禁
- 扫描指定目录
- 发现DRIFT级别漂移时退出码1
- 支持自定义扫描目录

## 3. 计算结果

### 3.1 生成的常量模块
- 包含15个物理常量（CODATA 2018 + ITTC）
- SHA256: `4d5230b21aecf0eb4cf5c2908fe22c878b0bfc64688b0167508dd42378f5ab6b`
- 支持pint量纲类型化

### 3.2 漂移审计结果（TensorPlatform仓）
扫描发现10680个疑似漂移，其中DRIFT级别示例：
- `generate_benchmark_figure.py:24`: 998.0 vs rho_sw (sea_water_density): 2.63e-02 [DRIFT]
- `generate_figures_broken_ice.py:19`: 3.0 vs π (pi): 4.51e-02 [DRIFT]
- `sdaa_benchmark_local.py:35`: 1000.0 vs rho_sw (sea_water_density): 2.44e-02 [DRIFT]

### 3.3 测试覆盖
- 8个pytest用例全部通过
- 验证YAML格式、生成器、扫描器、量纲导出

## 4. 结果图

### 4.1 常量漂移分布图
（由于是后端工具开发，无场量云图，以下为统计图表）

![常量漂移分布](docs/m34252/drift_distribution.png)

*图1: TensorPlatform仓内物理常量漂移分布统计*

### 4.2 扫描流程
```
YAML SSOT → 生成器 → Python模块/JSON快照
                ↓
        AST扫描器 → 漂移账本 → CI门禁
```

## 5. 注意点

### 5.1 局限性
- 当前仅扫描TensorPlatform仓，12仓全量扫描需配置多仓库路径
- 浮点精度问题：math.isclose(rel_tol=1e-12)可能漏检极小偏差
- 未覆盖非float字面量（如int常量可能隐含物理意义）

### 5.2 适用范围
- 适用于所有Python求解器仓库
- 支持CODATA/ITTC标准常量扩展
- 可集成到CI/CD流水线

### 5.3 踩坑记录
- 初始阈值1e-3过严，导致9.81 vs 9.80665被误判为DRIFT
- 调整检测阈值为5%，分级阈值保持1e-3
- 精确匹配需使用math.isclose避免浮点误差

## 6. 误差判定

| 常量 | 基准值 | 扫描发现值 | 相对偏差 | <3%? |
|------|--------|------------|----------|------|
| g | 9.80665 | 9.81 | 3.42e-04 | 是 |
| rho_sw | 1025.0 | 1000.0 | 2.44e-02 | 否 |
| pi | 3.14159 | 3.0 | 4.51e-02 | 否 |

*注：9.81是工程常用近似值，偏差<0.04%，可接受；1000.0是淡水密度近似，偏差2.4%，需修正*

## 7. 验证

### 7.1 测试命令
```bash
cd /root/tp-agent/work/m34252
python -m pytest tests/test_physics_constants.py -v
```

### 7.2 验收判据
- [x] YAML SSOT存在且格式正确
- [x] 生成器输出Python模块和JSON快照
- [x] JSON包含sha256
- [x] 常量包含所有必需字段
- [x] 扫描器检测DRIFT级别漂移
- [x] 扫描器不报告精确匹配
- [x] 量纲导出包含unit字段
- [x] 8个测试用例全部通过

## 8. 结论

本任务成功建立了物理常量单一真源（SSOT），实现了：
1. YAML/Python/JSON三格式导出
2. AST级漂移扫描机制
3. CI门禁集成
4. 量纲类型化支持

为跨12仓常量一致性管理提供了基础设施。
