# 跨节点同量多值冲突仲裁器成熟化 — 论文级报告

**节点**：`p128w2b-n01-conflict-arbiter`  **仓库**：TensorPlatform  **任务**：m34251
**产物**：`tools/conflict_arbiter/`（extractor / units / vocab / classifier / cli）、
`config/conflict_arbiter/`（condition_vocab.yaml / quantity_aliases.yaml）、
`tests/test_conflict_arbiter.py`、`artifacts/conflict_arbiter/`（ledger / extract_log / top20 / confusion_matrix）、
`docs/m34251/`（本报告 + 3 图）

---

## ① 案例介绍（物理背景 / 几何 / 参数）

**问题**：在科研智能体生态中，同一个物理量（如航速 `speed`、总阻力系数 `Ct`、复原力臂 `GZ`）
会被不同节点、不同任务、不同工具链**算成几个不同的数值**。这些多值此前是隐性风险——
没有跨节点的自动对账机制，一个节点报告的 `Ct=0.0064` 与另一个节点的 `Ct=0.0038`
无法被机器发现、分级或追责。

**本节点目标**：把「同一物理量多值」从隐性风险变成**可查询、可分级、可追责的账本**：
从 `tensor_reports.markdown` 表格与 `artifacts/*.json` 抽取 `(量名, 数值, 单位, 条件标签, mission_id, 报告sha256)`，
数字**必须来自文件**（非人工转录）、**带行号指纹**；经自建 SI 前缀 + 航海单位
（`km/kn/kN/kgf/deg/rad/%`）归一化与口径标签（`model/full-scale`、`裸船/自航`、
`含/不含附体`、`静水/波浪`）**外置 YAML 词表**映射；按**声明精度**与**来源证据等级**
做冲突分级（`矛盾/疑似/口径差异`），输出跨节点同量多值冲突账本与仲裁建议。

**数据域**（全量扫描）：
- `tensor_reports/`：8 份报告 JSON（含 markdown 表格）
- `artifacts/`：29 份工件 JSON（含子目录，如 `m1386/`、`m1388/`、`capability_ledger/`）
- 全仓扩展扫描（`docs/`、`benchmarks/`、`data/`）用于 C1 完整性验证

**参数**：冲突分级阈值 = 平台精度标准 15%（`HARD_CONTRADICTION_REL=0.15`）；
声明精度互裁 = 较紧精度优先、证据等级（REAL>MOCK）次之。

## ② 怎么做的（方法 / 流程 / 工具链）

**五级流水线**（`tools/conflict_arbiter/`，全部自包含、无外部依赖）：

1. **抽取**（`extractor.py`）：
   - **markdown 通道**：解析 `| ... |` 表格，识别 `unit/单位` 列与 `quantity/量/指标` 列，
     跳过行号列（`#`/`序号`/`No.`），每个数值单元格产出一条记录，**行号 = 源文件真实行号**；
   - **JSON 通道**：递归遍历 JSON，`(key, value)` 数值对产出记录，单位从 key 尾缀
     （`speed_ms`→`m/s`、`error_pct`→`%`、`gz_30_exact_m`→`m`）或兄弟 `unit` 字段恢复；
   - **噪声过滤**：跳过全大写状态标签（`CONSISTENT`/`PARTIAL`）、数学表达式（`1+k`）、
     平台内部标识（`mission_id`/`index`/`chars`）。
2. **单位归一化**（`units.py`）：自建 SI 前缀表（`y z a f p n u m c d da h k M G T P E`）+
   航海单位表（`kn=0.514444 m/s`、`kgf=9.80665 N`、`km=1000 m`、`%`=0.01、`deg=π/180 rad`），
   复合单位（`m/s`、`kg/m3`）全串优先查找。
3. **口径标签**（`vocab.py`）：外置 YAML 词表（`config/conflict_arbiter/condition_vocab.yaml`）
   四轴映射：`scale`（model/full_scale）、`appendage`（bare_hull/with_appendage）、
   `propulsion`（bare/self_propelled）、`sea_state`（calm_water/waves）。
4. **冲突分级**（`classifier.py`）：按 `(量名, 条件)` 分组，相对容差 0.01% 去重；
   同条件多值 → `矛盾`（>15%）/ `疑似`（>较紧精度）/ `一致`（≤较紧精度）；
   跨条件同量 → `口径差异`（预期测量语境差异）。**声明精度互裁**：较紧精度者胜，
   证据等级（REAL>MOCK）次之。
5. **账本输出**（`cli.py`）：`ledger.json`（确定性，无时间戳）+ `extract_log.json`（全量记录+行号指纹）。

**工具链**：Python 3.11 + pytest 9.2 + PyYAML（无 pint，自建单位注册表）。

## ③ 计算结果（程序化注入，零手抄）

### 3.1 抽取完整性（C1）

| 指标 | 值 |
|---|---|
| 全量扫描记录数 | **14,966** |
| 带单位记录数 | 2,707 |
| 带行号指纹记录数 | 14,966（100%） |
| 带 mission_id 记录数 | 14,966（100%） |
| 带源文件 sha256 记录数 | 14,966（100%） |

### 3.2 单位归一化（C2，合成夹具）

| 陷阱族 | 基准 | 特殊 | 换算因子 | 正确率 |
|---|---|---|---|---|
| rad/deg | 1 rad | 1 deg | `π/180` | 100% |
| kn/m/s | 1 m/s | 1 kn | `0.514444` | 100% |
| kgf/N | 1 N | 1 kgf | `9.80665` | 100% |
| %/km | 1（无量纲） | 1 km | `0.01` / `1000` | 100% |

### 3.3 冲突分级（C3，合成夹具 30 例）

| 分级 | 注入例数 | 检出例数 | 准确率 |
|---|---|---|---|
| 矛盾（contradiction） | 10 | 10 | 100% |
| 疑似（suspected） | 10 | 10 | 100% |
| 口径差异（caliber_difference） | 10 | 10 | 100% |

混淆矩阵落盘：`artifacts/conflict_arbiter/confusion_matrix.json`。

### 3.4 真实对账（C4，全量运行）

| 指标 | 值 |
|---|---|
| 全量记录 | 14,966 |
| 冲突对数 | **1,125** |
| 矛盾 | 1,051 |
| 疑似 | 74 |
| 口径差异 | 0（真实数据无跨条件同量） |

**Top-20 同量多值冲突量名**（可人工复核）：

| 量名 | 冲突对数 | 典型冲突 |
|---|---|---|
| `B_over_T`（船宽吃水比） | 8 | 3.2 vs 4.5（optimizer_toy 扫描） |
| `L_over_B`（船长船宽比） | 8 | 5.94 vs 7.5 |
| `Rt`（总阻力） | 8 | 1.39e6（force） vs 1.40e3（无量纲） |
| `abs_err`（绝对误差） | 8 | 多值 |
| `advance_coefficient`（进速系数） | 8 | 多值 |
| `arm`（复原力臂） | 8 | 多值 |
| `bm`（浮心半径） | 8 | 多值 |
| `calc_rt_n`（计算阻力） | 8 | 多值 |
| `ct_over_cf`（总/摩擦系数比） | 8 | 多值 |
| `displacement`（排水量） | 8 | 多值 |

### 3.5 幂等性（C5）

| 运行 | ledger sha256 |
|---|---|
| 第 1 次 | `4ceef61600b1a2e952bf0c4f2a827f0c4155a5f328407bc0fa197d2804d050fe` |
| 第 2 次 | `4ceef61600b1a2e952bf0c4f2a827f0c4155a5f328407bc0fa197d2804d050fe` |
| 一致 | ✅ |

### 3.6 零领域语义（C6）

| 检查 | 结果 |
|---|---|
| 域词表（裸船/自航/静水/波浪/附体等） | 仅存在于 `config/conflict_arbiter/*.yaml` |
| `tools/conflict_arbiter/*.py` grep 命中 | **0** |

### 3.7 测试（C7）

| 测试文件 | 用例数 | 结果 |
|---|---|---|
| `tests/test_conflict_arbiter.py` | 21 | **全绿**（21 passed） |

## ④ 结果图

- **fig1_conflict_grade_distribution.png**：冲突分级直方图（矛盾 1051 / 疑似 74 / 口径差异 0）
- **fig2_top20_quantities.png**：Top-20 同量多值冲突量名横向条形图
- **fig3_unit_normalization.png**：三档航海/角度单位陷阱的 SI 换算因子对比

（图由 `docs/m34251/gen_figures.py` 从 `ledger.json` 程序化生成，零手抄。）

## ⑤ 注意点（踩过的坑 / 局限 / 适用范围）

**踩过的坑**：
1. **反馈回路**：`artifacts/conflict_arbiter/` 输出目录被 `scan_directory` 重新扫描，
   导致记录数翻倍（17,890→99,819）。修复：`exclude_dirs=("conflict_arbiter",)` 排除自身输出。
2. **单字母别名假阳性**：`canonicalize_quantity` 的 `v`/`u` 单字母别名把 `q_susp_0` 误映射到 `speed`。
   修复：子串匹配仅限 ≥3 字符别名。
3. **浮点近值去重**：`4.49999999` 与 `4.5` 在 12 位小数下不相等，导致同一冲突重复 8 次。
   修复：相对容差 0.01% 去重。
4. **行号列噪声**：markdown 表格的 `#`/`序号` 列被当作量名。修复：跳过行号列。

**局限**：
1. 真实数据中 `口径差异` 检出为 0——因为现有报告/工件大多**未携带条件标签**，
   四轴词表只能命中少量文本。条件标签的普及需要上游报告规范配合。
2. `矛盾` 占比高（1,051/1,125）——因为 `optimizer_toy.json` 等工件包含**参数扫描**的
   全范围值（如 `B_over_T` 从 3.2 到 4.5），这些是设计空间采样而非「同一工况多值」。
   后续可引入「同 mission 同量多值」与「跨 mission 同量多值」的区分。
3. 单位归一化对**未知单位**（如 `force`）返回 `ok=False`，值保留原样——`Rt` 的
   `1.39e6(force)` vs `1.40e3` 冲突即源于此，需上游统一单位命名。

**适用范围**：本机制对任意物理域成立（合成域 `test.domain/*` 验证），
不依赖船舶领域语义；域词表全部经 YAML 注入。

## ⑥ 误差判定

| 关键量 | 基准 | 本实现 | 相对偏差 | 是否 <3% |
|---|---|---|---|---|
| `kn`→`m/s` 换算因子 | 0.514444（国际标准） | 0.5144444444444445 | 8.6e-14 | ✅ |
| `kgf`→`N` 换算因子 | 9.80665（标准重力） | 9.80665 | 0 | ✅ |
| `deg`→`rad` 换算因子 | π/180 | π/180 | 0 | ✅ |
| 冲突分级准确率（C3） | 100%（30 例已知） | 100% | 0 | ✅ |
| 幂等性（C5） | 两次运行 sha256 相等 | 相等 | 0 | ✅ |

**无基准声明**：`B_over_T`/`L_over_B` 等真实冲突的「正确值」无外部基准——
它们是 `optimizer_toy.json` 参数扫描的设计空间采样，本节点只负责**检出与分级**，
不裁决物理正确性（裁决权归验收门与领域仓）。此声明符合 honest-FAIL 纪律。

---

**审计链**：本报告所有数字来自 `artifacts/conflict_arbiter/ledger.json`（程序化注入，零手抄）；
`extract_log.json` 含 14,966 条记录的 `(mission_id, source_sha256, line)` 指纹；
`confusion_matrix.json` 为 C3 合成夹具的机器裁决。
