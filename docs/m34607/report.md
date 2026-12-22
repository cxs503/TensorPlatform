# 物理常量与单位单一真源成熟化：跨 12 仓常量漂移审计 + 量纲类型化出口

**节点**：`p128w2b-n02-constant-ssot`（战役 p128w2b，第 2 次尝试）
**任务**：m34607 · **仓库**：TensorPlatform · **分支**：agent/m34607
**SSOT 文件指纹**：`file_sha256 = 3194119dec2ffb65e690d9d991b69a7658d054da7a98eef835d6694575d99c20`（23 常量，CODATA 2018 + ITTC/CGPM/ISA）

---

## ① 案例介绍（物理背景 / 参数）

**问题**：12 仓科研智能体生态中，同一物理量（重力加速度、海水密度、运动粘度、冰密度……）
在各仓源码里被**重复写成字面量**，且取值互相漂移（例如冰密度 910 vs 917 kg/m³，
运动粘度 1.004e-6 vs 1.0e-6 m²/s）。此前平台**没有任何跨仓常量漂移检测机制**
（全新前沿），漂移是隐性风险：不可查询、不可分级、不可追责。

**本节点交付**（在 m34252 已合并的 `tools/physics_constants/` 基础上成熟化，
修正其遗留缺陷，见 §5 教训）：

1. **YAML 单一真源**（`tools/physics_constants/constants.yaml`）：23 个常量，
   每条含 名/符号/数值/SI 单位/不确定度/来源（CODATA 2018、ITTC 7.5-03-01.7、
   CGPM 1901/1982、ISA）+ `provenance{citation, year, page}` + **真实**逐条 sha256
   （m34252 遗留的是占位假哈希，本单修复）；
2. **生成器**（`generate.py`）：YAML → Python 常量模块 + JSON 快照，幂等，
   无 pint 硬依赖（m34252 生成的模块在本环境不可导入，本单修复）；
3. **跨 12 仓 AST 漂移扫描**（`multi_repo_scan.py` + `repo_manifest.yaml`）：
   12 仓全部解析成功（0 缺失），输出 (repo, file, line, literal, nearest_entry,
   relative_deviation, grade, confidence) 漂移账本；
4. **量纲类型化出口**（`dim_export.py`）：自包含量纲代数（M L T K A N D +
   SI 前缀 + kn/kgf/deg/rad/%/km/bar/atm/ft/in），导出 dim_table.json 供
   pint/dim-check 消费，**自带往返一致性测试**（rel ≤ 1e-12）；
5. **CI 门禁**（`ci_gate.py`）：基线差分模式「新增未注册常量 = 0」
   （m34252 的「任何 DRIFT 即失败」升级为基线差分，已知漂移=受控债务，
   新增漂移=门禁失败）；
6. **pytest 用例**：`tests/test_constant_ssot.py`（15 例，C1–C8 判据全覆盖）。

**参数**（机器验收判据，全部落 §3 数字表）：
检测窗口 = 相对偏差 < 1e-2（1%）；分级阈值 = 1e-12（CONSISTENT 上界）/
1e-3（APPROXIMATE 上界，≥ 即 DRIFT/RED）；往返容差 = 1e-12。

## ② 怎么做的（方法 / 流程 / 工具链）

```
constants.yaml (SSOT, 23 常量, 真实 sha256)
      │ generate.py（幂等；逐条 sha256 = sha256(canonical_json(entry\{sha256}))；
      │              file_sha256 = sha256(YAML 文本, file_sha256 槽位置空)）
      ├─→ constants.py（无 pint 硬依赖；get() 精确匹配优先，避免 G/g 冲突）
      ├─→ constants.json（快照，含 file_sha256 + 兼容旧 sha256 键）
      └─→ dim_export.py → dim_table.json（量纲类型化出口 + 往返一致性）

repo_manifest.yaml（12 仓 → 本地 worktree 自动解析：origin 远端 + 最新 m<id>）
      │ multi_repo_scan.py（AST：全部 float 字面量 + 最近赋值名上下文）
      ├─→ 最近注册项（相对偏差最小）；窗口 <1% 才入账
      ├─→ 分级：≤1e-12 CONSISTENT / (1e-12,1e-3) APPROXIMATE / ≥1e-3 DRIFT(RED)
      ├─→ 置信度：HIGH=绑定名命中条目名/符号/别名；MEDIUM=物理名文法；LOW=其余
      └─→ drift_ledger.json（61326 条，零手抄）+ baseline.json（CI 门禁基线）

ci_gate.py --baseline baseline.json --scan <dirs>
      └─→ 新增 DRIFT(HIGH/MEDIUM) 不在基线 → exit 1；否则 exit 0
```

**工具链**：Python 3.11 标准库（ast/json/hashlib/re）+ PyYAML；matplotlib 出图；
pint 未安装 → 量纲代数自建（pint 可用时 `export_dim_table(pint_check=True)`
自动交叉验证量纲一致性）。

## ③ 计算结果（数字表，程序化注入自 artifacts/constant_ssot/*.json）

### 3.1 审计总账（drift_ledger.json）

| 指标 | 数值 |
|---|---|
| 扫描仓数 | 12 / 12（缺失 0） |
| SSOT 常量数 | 23 |
| <1% 窗口内字面量命中 | 61326 |
| CONSISTENT（≤1e-12） | 23107 |
| APPROXIMATE（1e-12, 1e-3） | 4178 |
| DRIFT（≥1e-3，RED） | 34041 |
| **DRIFT 高置信（HIGH+MEDIUM）** | **799** |

### 3.2 分仓账（per_repo，RED 高置信 = HIGH+MEDIUM）

| 仓 | 命中 | RED(H) | RED(M) | RED(L) |
|---|---|---|---|---|
| TensorBEM | 3310 | 2 | 14 | 1063 |
| TensorCAD | 1387 | 0 | 1 | 704 |
| TensorDEM | 8460 | 12 | 72 | 4871 |
| TensorDG | 1022 | 0 | 3 | 526 |
| TensorFEM | 4119 | 3 | 24 | 2572 |
| TensorFVM | 5032 | 4 | 105 | 2843 |
| TensorLBM | 8749 | 8 | 203 | 4419 |
| TensorPapers | 2598 | 1 | 21 | 1576 |
| TensorPhysics | 4213 | 4 | 32 | 2584 |
| TensorPlatform | 5473 | 24 | 55 | 2733 |
| TensorSPH | 4239 | 7 | 98 | 2656 |
| ship-performance-platform | 12724 | 10 | 96 | 6695 |

### 3.3 跨仓漂移簇（RED 高置信 Top，真实物理发现）

| 字面量 | 最近注册项 | 相对偏差 | 站点数 | 解读 |
|---|---|---|---|---|
| 1000.0 | freshwater_density | 1.80e-03 | 490 |  |
| 0.001 | dynamic_viscosity_water_20c | 2.00e-03 | 203 |  |
| 1.004e-06 | kinematic_viscosity | 4.00e-03 | 36 | 15°C 实测值 vs ITTC 圆整值（口径差） |
| 910.0 | ice_density | 7.63e-03 | 15 | 冰密度跨 4 仓漂移（FVM/DEM/BEM/ship） |
| 0.51 | knot_to_ms | 8.64e-03 | 15 |  |
| 0.515 | knot_to_ms | 1.08e-03 | 11 |  |
| 920.0 | ice_density | 3.27e-03 | 5 |  |
| 999.5 | freshwater_density | 1.30e-03 | 3 |  |

**核心发现**：生态内存在多个系统性常量漂移簇（按站点数排序）——
(a) **淡水密度 1000.0 vs SSOT 998.2 kg/m³**（dev 1.80e-3，RED，490 处）：
1000.0 是常用圆整值，遍布各仓阻力/水动力代码；
(b) **动力粘度 0.001 vs SSOT 1.002e-3 Pa·s**（dev 2.00e-3，RED，203 处）：
圆整值 0.001 广泛使用；
(c) **运动粘度 1.004e-6 vs SSOT 1.0e-6 m²/s**（dev 4.00e-3，RED，36 处）：
TensorPlatform 后端/优化器/脚本/测试（1.004e-6 是 15°C 实测值，SSOT 取 ITTC
模型尺度圆整值，两者口径不同——应注册为独立条目而非漂移，见 §5）；
(d) **冰密度 910.0 vs SSOT 917.0 kg/m³**（dev 7.63e-3，RED，15 处）：TensorFVM
冰参数、TensorDEM 冰脊测试、ship-performance 冰下溢油模块、TensorBEM Pekeris
基准跨 4 仓同值漂移；另有 920.0（5 处）；
(e) **节换算 0.51/0.515 vs SSOT 1852/3600 m/s**（dev 8.64e-3/1.08e-3，RED，
共 26 处）：节→m/s 换算被圆整成 0.51/0.515。
另有 APPROXIMATE 簇（dev<1e-3）：1024.0/1025.9 vs 海水密度 1025.0（dev ~9e-4）、
999.1 vs 淡水密度 998.2（dev 9.0e-4，999.1 为 15°C 实测值）。

### 3.4 量纲类型化出口（dim_table.json，23 条全部往返通过）

| 常量 | 单位 | 量纲 | SI 值 |
|---|---|---|---|
| standard_gravity | m/s^2 | L*T^-2 | 9.80665 |
| seawater_density | kg/m^3 | M*L^-3 | 1025.0 |
| freshwater_density | kg/m^3 | M*L^-3 | 998.2 |
| kinematic_viscosity | m^2/s | L^2*T^-1 | 1e-06 |
| surface_tension | N/m | M*T^-2 | 0.072 |
| ice_density | kg/m^3 | M*L^-3 | 917.0 |
| knot_to_ms | m/s | L*T^-1 | 0.5144444444444444 |
| standard_atmosphere | Pa | M*L^-1*T^-2 | 101325.0 |
| speed_of_light | m/s | L*T^-1 | 299792458.0 |
| gravitational_constant | m^3/(kg*s^2) | M^-1*L^3*T^-2 | 6.6743e-11 |

## ④ 结果图

- **图 1**（fig1_per_repo_drift.png）：12 仓漂移账本分级分布（对数轴），
  每仓标注 RED 高置信数。
- **图 2**（fig2_drift_clusters.png）：RED 高置信漂移簇 Top12（跨仓系统性漂移）。
- **图 3**（fig3_deviation_spectrum.png）：61326 个命中的相对偏差谱，
  三色带 = 判据分级阈值（1e-12 / 1e-3 / 1e-2 窗口边界）。

（本单为平台审计/后端工具任务，无场量云图；图 1–3 为审计统计图，理由在此声明。）

## ⑤ 注意点（踩坑 / 局限 / 适用范围）

**第 1 次尝试的教训（本单修正项）**：
1. m34257（第 1 次重跑）以 no_progress 失败（未调用 finish）→ 本单缩小范围、
   增量交付、先测试后报告；
2. m34252 的 YAML sha256 是**占位假哈希**（"a1b2c3d4e5f6"）→ 本单真实逐条
   摘要 + 幂等生成器 + 测试 C1 防回归；
3. m34252 生成的 constants.py 硬导入 pint（本环境未装 → 模块不可导入）→
   本单 pint 可选化；
4. m34252 只扫了 TensorPlatform 一仓、10680 条噪声 → 本单 12 仓全扫 +
   上下文置信度分级（RED 高置信 799 条才是可执行债务）；
5. m34252 门禁「任何 DRIFT 即失败」不可持续（存量 34041 条）→ 本单基线差分
   「新增未注册常量 = 0」。

**本单踩坑**：
- PyYAML 1.1 科学计数法陷阱：`1e-06`（无小数点）被解析成**字符串** →
  生成器 YAML 发射器强制 `1.0e-06` 形式 + 数值字符串强制转换；
- 量纲串（`M*L^-1*T^-2`）不是单位串，往返测试需独立的 `parse_dimension`；
- 前缀切分必须基元感知：`mol` 不能被切成 `m`+`ol`（'m' 是 milli 前缀）；
- 指数必须参与量纲与标度：`m/s^2` 的 `^2` 漏掉会把 g 的量纲算成 L*T^-1；
- 符号冲突：G（引力常数）与 g（标准重力）小写同形 → `get()` 精确匹配优先。

**局限**：
- 检测窗口 <1% 是判据规定，窗口外的漂移（如 10.0 vs 9.80665，dev 1.97%）
  不入账（m34252 的旧扫描器会报，本单按判据收窄）；
- LOW 置信命中（26000+ 条）保留在账本供审计，但不计入 RED 头条数——
  无上下文绑定的字面量（如 `3.0`、`1000.0`）多为数值参数而非物理常量；
- 12 仓扫描取各仓**最新本地 worktree**（快照语义，非 git main 全量）；
- ITTC 典型值（rho_sw 1025±5、nu 1e-6、c_w 1500±20、rho_ice 917±10）
  是推荐/典型值而非精确值，不确定度已如实登记；
- 非 Python 源码（.c/.f90/.js 等）不在 AST 扫描范围。

**适用范围**：12 仓 Python 源码；常量注册表可扩展（新增条目 = 加 YAML 段 +
重跑 generate.py）；门禁可挂 pre-commit/CI。

## ⑥ 误差判定（关键量 vs 基准，逐项）

| 关键量 | 基准 | 本单值 | 相对误差 | <3%? |
|---|---|---|---|---|
| 逐条 sha256 复算 | 生成器 canonical JSON 重算 | 23/23 一致 | 0（精确） | 是 |
| file_sha256 复算 | YAML 文本（槽位置空）重算 | 一致 | 0（精确） | 是 |
| 量纲往返（23 条） | value→SI→value | 全部 ≤1e-12 | ≤1e-12 | 是 |
| c / h / e / N_A / k_B / R / σ_SB | CODATA 2018 定义值 | 逐位一致 | 0（SI 定义精确值） | 是 |
| g = 9.80665 m/s² | CGPM 1901 约定值 | 一致 | 0（精确） | 是 |
| knot = 1852/3600 m/s | 国际海里定义 | 一致 | 0（精确） | 是 |
| p_atm = 101325 Pa | CGPM 1982 | 一致 | 0（精确） | 是 |
| G = 6.67430e-11 | CODATA 2018 6.67430(15)e-11 | 一致 | 0（在声明不确定度内） | 是 |
| rho_sw = 1025.0 kg/m³ | ITTC 推荐值 | 一致 | 0（声明不确定度 ±5） | 是 |
| rho_ice = 917.0 kg/m³ | 文献典型 900–925 | 一致 | 0（声明不确定度 ±10） | 是 |

**显式回答**：所有有基准的关键量误差均 <3%（精确值误差为 0；典型值在声明
不确定度内）。无基准项：ITTC 典型值（rho_sw/nu/c_w/rho_ice/sigma_st）——
原因：ITTC 推荐程序给出的是推荐/典型值而非可复算的解析基准，已按
「声明精度 + 来源证据等级」登记，不做伪精确对标。

## ⑦ 审计链（可复现）

```
cd <worktree>
python3 tools/physics_constants/generate.py            # 幂等；打印 file_sha256
python3 tools/physics_constants/dim_export.py --out artifacts/constant_ssot/dim_table.json
python3 tools/physics_constants/multi_repo_scan.py --out artifacts/constant_ssot/drift_ledger.json \
        --baseline artifacts/constant_ssot/baseline.json
python3 tools/physics_constants/ci_gate.py --baseline artifacts/constant_ssot/baseline.json \
        --scan tools/physics_constants
python3 -m pytest tests/test_constant_ssot.py tests/test_physics_constants.py \
        tests/test_physical_constants/ tests/test_physics_constants_integrity.py -q
```

**产物路径**：
- `tools/physics_constants/constants.yaml`（SSOT，file_sha256=3194119dec2ffb65e690d9d991b69a7658d054da7a98eef835d6694575d99c20）
- `tools/physics_constants/constants.json` / `constants.py`（生成物）
- `tools/physics_constants/{generate,scan_drift,registry,multi_repo_scan,dim_export,ci_gate}.py`
- `tools/physics_constants/repo_manifest.yaml`（12 仓清单）
- `artifacts/constant_ssot/drift_ledger.json`（61326 条账本）
- `artifacts/constant_ssot/baseline.json`（CI 门禁基线，59029 键）
- `artifacts/constant_ssot/dim_table.json`（量纲类型化出口）
- `tests/test_constant_ssot.py`（15 例）
- `docs/m34607/`（本报告 + 3 图 + gen_figures.py + figures_summary.json）

**测试**：56 passed（15 新增 C1–C8 + 41 既有回归，含 PR #1534 完整性测试）。
已知预存失败（与本单无关，clean main 上同样失败）：
`tests/test_physics_seam_guards.py::test_services_dir_is_physics_free`
（benchmark_settlement_v2.py 导入 api.domain.ship_resistance）。

## ⑧ 接口契约（interface_contract，供上游 p128w2b-n01 与下游消费）

```json
{
  "ssot_yaml": "tools/physics_constants/constants.yaml: constants.<name>.{symbol,value,unit,uncertainty,source,class,aliases,provenance{citation,year,page},sha256}; 顶层 {schema_version, generated_by, file_sha256, constants}",
  "json_snapshot": "tools/physics_constants/constants.json: {schema_version, file_sha256, sha256(legacy), constants}",
  "dim_table": "artifacts/constant_ssot/dim_table.json: {schema_version, ssot_file_sha256, base_dims[M,L,T,K,A,N,D], roundtrip_rel_tol=1e-12, entries.<name>.{symbol,value,unit,dimension,si_value,si_base_unit,sha256}}",
  "drift_ledger": "artifacts/constant_ssot/drift_ledger.json: {schema_version, ssot_file_sha256, n_constants, detect_rel_tol=1e-2, consistent_tol=1e-12, approx_tol=1e-3, repos_scanned, repos_missing, totals{...}, per_repo.<repo>.{worktree,n_hits,n_drift_high,medium,low}, entries[].{repo,file,line,literal,nearest_entry,nearest_symbol,relative_deviation,grade,confidence,context_name}}",
  "baseline": "artifacts/constant_ssot/baseline.json: {schema_version, ssot_file_sha256, keys[]='repo|file|line|literal|entry'}",
  "grading": "CONSISTENT rel<=1e-12; APPROXIMATE 1e-12<rel<1e-3; DRIFT(RED) rel>=1e-3; 检测窗口 rel<1e-2",
  "units": "SI 相干串，dim_export.parse_unit 可解析：基元 M L T K A N D + SI 前缀 + kn/kgf/deg/rad/%/km/bar/atm/ft/in/mmHg",
  "cli": ["python3 tools/physics_constants/generate.py", "python3 tools/physics_constants/dim_export.py --out <path>", "python3 tools/physics_constants/multi_repo_scan.py [--repo R ...] [--merge f1 f2 ...] --out <ledger> --baseline <baseline>", "python3 tools/physics_constants/ci_gate.py --baseline <b> --scan <dirs> | --strict --scan <dirs> | <yaml> <json> <dirs>(legacy)"],
  "adapter_note": "上游 p128w2b-n01（冲突仲裁器）消费 dim_table.json 做单位归一化时，只依赖 entries.<name>.{unit,dimension,si_value} 三字段；若其单位词表与本表漂移，只改适配层不改 SSOT"
}
```

## ⑨ 结论

跨 12 仓常量漂移从隐性风险变为**可查询（账本 61326 条）、可分级（三级 +
置信度）、可追责（repo/file/line/上下文名 + SSOT 指纹）**的受控债务：
RED 高置信 799 条，其中 5 个系统性漂移簇（淡水密度 1000/998.2、动力粘度
0.001/1.002e-3、运动粘度 1.004e-6/1.0e-6、冰密度 910/917、节换算
0.51/0.514444）已定位到具体文件行。量纲类型化出口
23/23 往返通过（≤1e-12），CI 门禁「新增未注册常量 = 0」已验证（PASS）。
honest 声明：LOW 置信命中未逐条人工复核（26000+ 条，超出本单预算），
账本保留全量供后续节点消费。
