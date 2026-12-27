# 能力台账 21 项逐项证据链（CAP-LEDGER-EVIDENCE / m35548）

> 锚点 = `CAP-LEDGER-EVIDENCE`（提案池 p9405/w1）· 任务 = 能力台账 21 项逐项证据链补全
> 产物：本文件 + `artifacts/capability_ledger_evidence_r165/`（快照、复核器、机器判据矩阵）
> 数字来源：`evidence_matrix.json` / `stats.json` 由 `verify_evidence.py --write-report` 程序化注入（零手抄）。

## ① 案例介绍

**对象。** 船舶总体性能平台的能力台账把「某项能力处于什么证据等级」作为对外承诺：
`REAL`（真实算法且对标误差在 15% 阈值内）· `MOCK`（硬编码/随机/误差超阈）· `STUB`（空壳）·
`WITHHELD`（证据不足，默认未验证）· `NOT_SUPPORTED`（不支持）。

**本单要解决的问题。** 21 项能力此前只有「等级」这一列是机器可读的，缺少**逐项证据路径**与
**可独立复核的判定**：读者无法回答「凭哪份文件判的？我怎么复算同一个结论？」。本单把三件事
绑定起来：(1) 等级来自 `audit_capabilities` 工具对平台 harness 工件的一次字节级快照；
(2) 每项给出仓内主证据路径；(3) 每项给出单命令可复跑的判定。

**输入（全部来自仓内文件，非手抄）**

| 输入 | 值 | 路径 |
|---|---|---|
| 正典台账条目数 | 21 | `artifacts/capability_ledger/capability_ledger.json`（sha256 `618d37ff38a162da`） |
| 能力注册表条目数 | 23 | `config/capabilities.json` |
| `audit_capabilities` 快照条目数 | 22 | `artifacts/capability_ledger_evidence_r165/live_capabilities_raw.json`（sha256 `3c376168b440a55f`） |
| 快照 as_of | 2026-12-14T13:09:30.540008+00:00 | `snapshot_meta.json` |
| 等级阈值 | 15 %（`max_reference_error_pct`） | `config/capability_ledger.v1.json` |
| 自检判据数（每行） | 13 项（NOT_SUPPORTED 行 14 项；含 `grade_matches_pin`） | `verify_evidence.py:verify` |

**快照身份。** `audit_capabilities` 读取的实测路径为
`/root/ship-performance-platform-incoming/ship-performance-platform/backend/platform_harness/capabilities.json`，
本单把该文件按字节冻结入库（`live_capabilities_raw.json`），sha256 与 `snapshot_meta.json` 互绑，
`verify_evidence.py` 每次运行都重算 sha 并重新解析等级（`snapshot_binding` 判据）。

## ② 怎么做的（方法 / 流程 / 工具链）

1. **取工具输出并冻结**：调用 `audit_capabilities`（返回 22 项：注册表 23 项里除
   `ice.resistance.dem_straight_ahead` 外的全部条目），把其数据源工件原样复制为
   `live_capabilities_raw.json`，连同工具原始输出文本、sha256、as_of 落到 `snapshot_meta.json`。
2. **逐项绑定证据路径**：在 `verify_evidence.py:PRIMARY` 维护 21 项正典能力 + 2 项注册表新增能力的
   仓内主证据文档映射；每项至少 1 个路径，脚本逐条断言 `os.path.exists`。
3. **逐项 13 条机器判据**（NOT_SUPPORTED 行追加 `not_supported_not_empty`，任一为假即 `FAIL`）：
   `snapshot_member` · `grade_non_empty` · `grade_enum` · `primary_paths_declared` ·
   `primary_paths_exist` · `registry_entry` · `registry_level_enum` · `ledger_entry` ·
   `ledger_resolved_entry` · `snapshot_binding`（重读快照重算等级与行内等级一致）·
   `not_supported_not_empty`（若等级为 NOT_SUPPORTED 则必须同时有等级+路径+原因）· `grade_source_present` · `grade_matches_pin`（与 `grade_pins.json` 独立钉住的等级一致，防静默漂移）。
4. **跨源对账**（只标记、不静默）：live 快照等级 vs 正典台账对账等级（`live_vs_ledger`）、
   live 快照等级 vs 注册表等级（`live_vs_registry_same`），差异逐条列出（见 ③.4）。
5. **全局身份校验**：快照 sha256 与 meta 一致 · 台账文件 sha256 与 `ledger_contract.json` 一致 ·
   台账条目数与契约一致 · 21 行全 PASS · 无空项。
6. **工具链**：纯 Python 3 标准库（json/hashlib/argparse），离线零网络；`--check-only` 只判不写盘，
   `--capability <id>` 单行复核，`--write-report` 从矩阵重生成本文件。

## ③ 计算结果（程序化注入）

### 3.1 证据分级统计表

**21 项正典能力**

| 证据等级 | 项数 | 占比 |
|---|---|---|
| `REAL` | 2 | 9.5% |
| `WITHHELD` | 14 | 66.7% |
| `MOCK` | 3 | 14.3% |
| `STUB` | 1 | 4.8% |
| `NOT_SUPPORTED` | 1 | 4.8% |
| **合计** | **21** | **100.0%** |

**注册表 23 项（含 2 项新增）**

| 证据等级 | 项数 | 占比 |
|---|---|---|
| `REAL` | 2 | 8.7% |
| `WITHHELD` | 16 | 69.6% |
| `MOCK` | 3 | 13.0% |
| `STUB` | 1 | 4.3% |
| `NOT_SUPPORTED` | 1 | 4.3% |
| **合计** | **23** | **100.0%** |

### 3.2 21 项逐项证据台账

| # | capability_id | 域 | 证据等级 | grade_source | 证据数 | matched 报告数 | 主证据路径 | vs 正典台账 | 判定 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `propeller.open_water` | 推进 | **MOCK** | evidence | 15 | 3 | `docs/verification/PROPULSION_OPENWATER_M1584.md`<br>`docs/verifier/PROPELLER_OPEN_WATER_VERIFICATION.md` | AGREE | PASS |
| 2 | `calc.stability` | 稳性 | **REAL** | evidence | 40 | 39 | `docs/m32187/m32187_stability_mock_to_real.md`<br>`docs/reports/m1564_stability_adjudication.md` | AGREE | PASS |
| 3 | `calc.resistance` | 阻力 | **MOCK** | evidence | 160 | 136 | `docs/verification/inline_resistance_audit_2026-11-01.md` | DIFFERS | PASS |
| 4 | `geometry.hydro_curves` | 几何 | **REAL** | evidence | 33 | 1 | `docs/verif/geometry_hydrostatics/REPORT.md` | DIFFERS | PASS |
| 5 | `geometry.generate` | 几何 | **WITHHELD** | evidence | 103 | 1 | `docs/verification/GEOMETRY_CAPABILITY_AUDIT.md` | AGREE | PASS |
| 6 | `geometry.list_models` | 几何 | **WITHHELD** | registry_initial | 0 | 0 | `docs/capability_audit_v3_report.md` | AGREE | PASS |
| 7 | `geometry.verify_official` | 几何 | **WITHHELD** | weak_evidence_only | 11 | 11 | `docs/verif/geometry_hydrostatics/REPORT.md` | AGREE | PASS |
| 8 | `shiphull.generate` | 几何 | **WITHHELD** | evidence | 6 | 1 | `docs/verification/GEOMETRY_CAPABILITY_AUDIT.md` | AGREE | PASS |
| 9 | `stdmodels.lookup` | 数据 | **WITHHELD** | weak_evidence_only | 81 | 81 | `docs/reports/m1876_stdmodels_lookup_audit.md` | AGREE | PASS |
| 10 | `gov.stats` | 平台 | **WITHHELD** | weak_evidence_only | 36 | 36 | `docs/capability_audit_v3_report.md` | AGREE | PASS |
| 11 | `knowledge.docs` | 平台 | **MOCK** | evidence | 119 | 1 | `docs/capability_audit_v3_report.md` | DIFFERS | PASS |
| 12 | `dev.gate_5415` | 开发 | **WITHHELD** | weak_evidence_only | 22 | 22 | `docs/capability_audit_v3_report.md` | AGREE | PASS |
| 13 | `dev.git` | 开发 | **WITHHELD** | evidence | 6 | 6 | `docs/capability_audit_v3_report.md` | AGREE | PASS |
| 14 | `dev.logs` | 开发 | **WITHHELD** | weak_evidence_only | 4 | 4 | `docs/verification/CAPABILITY_EVIDENCE_AUTOMATION_M12525.md` | AGREE | PASS |
| 15 | `dev.nginx_audit` | 开发 | **WITHHELD** | registry_initial | 0 | 0 | `docs/capability_audit_v3_report.md` | AGREE | PASS |
| 16 | `dev.probe` | 开发 | **WITHHELD** | evidence | 20 | 17 | `docs/capability_audit_v3_report.md` | AGREE | PASS |
| 17 | `dev.restart` | 开发 | **WITHHELD** | evidence | 2 | 2 | `docs/verification/CAPABILITY_EVIDENCE_AUTOMATION_M12525.md` | AGREE | PASS |
| 18 | `dev.services` | 开发 | **WITHHELD** | registry_initial | 0 | 0 | `docs/capability_audit_v3_report.md` | AGREE | PASS |
| 19 | `ai.predict` | AI | **NOT_SUPPORTED** | registry_initial | 4 | 4 | `docs/m34582/P336W3_N05_closure_protocol.md`<br>`docs/audit/IN21_A1_capability_audit.md` | DIFFERS | PASS |
| 20 | `methods.computation` | 方法 | **WITHHELD** | evidence | 57 | 5 | `docs/m34582/P336W3_N05_closure_protocol.md` | AGREE | PASS |
| 21 | `misc.stubs` | 杂项 | **STUB** | registry_initial | 1 | 1 | `docs/audit/IN21_A1_capability_audit.md`<br>`docs/capability_audit_v3_report.md` | DIFFERS | PASS |

**附录（注册表新增、不在 21 正典台账内）**

| # | capability_id | 域 | 证据等级 | grade_source | 证据数 | matched 报告数 | 主证据路径 | vs 正典台账 | 判定 |
|---|---|---|---|---|---|---|---|---|---|
| 22 | `optimizer.gopt.nsga2` |  | **WITHHELD** | weak_evidence_only | 1 | 1 | `docs/m30161/report.json` | LEDGER_MISSING | PASS |
| 23 | `ice.resistance.dem_straight_ahead` |  | **WITHHELD** | registry_initial(publish_lag:未入harness快照) | n/a | 0 | `docs/m34276/evidence/ice.resistance.dem_straight_ahead/report.json` | LEDGER_MISSING | PASS |

### 3.3 逐项复现命令（每项一条，均可独立跑）

```bash
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability propeller.open_water --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability calc.stability --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability calc.resistance --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability geometry.hydro_curves --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability geometry.generate --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability geometry.list_models --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability geometry.verify_official --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability shiphull.generate --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability stdmodels.lookup --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability gov.stats --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability knowledge.docs --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability dev.gate_5415 --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability dev.git --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability dev.logs --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability dev.nginx_audit --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability dev.probe --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability dev.restart --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability dev.services --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability ai.predict --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability methods.computation --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability misc.stubs --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability optimizer.gopt.nsga2 --check-only
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability ice.resistance.dem_straight_ahead --check-only
# 全量自检（21 正典 + 2 附录行 + 全局身份校验）：
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --check-only
```

### 3.4 跨源对账（差异显式成行）

**live 快照 vs 正典台账对账等级：差异 5 项**

| capability_id | live 快照等级 | 正典台账对账等级 | grade_source | 证据数 |
|---|---|---|---|---|
| `calc.resistance` | **MOCK** | WITHHELD | evidence | 160 |
| `geometry.hydro_curves` | **REAL** | WITHHELD | evidence | 33 |
| `knowledge.docs` | **MOCK** | WITHHELD | evidence | 119 |
| `ai.predict` | **NOT_SUPPORTED** | WITHHELD | registry_initial | 4 |
| `misc.stubs` | **STUB** | WITHHELD | registry_initial | 1 |

**注册表相对正典台账的覆盖缺口：2 项**

| capability_id | 注册表 | 快照 | 正典台账 | 证据等级（附录） |
|---|---|---|---|---|
| `optimizer.gopt.nsga2` | ✅ | ✅ | ❌ | WITHHELD |
| `ice.resistance.dem_straight_ahead` | ✅ | ❌ | ❌ | WITHHELD |

### 3.5 自检结果

| 全局判据 | 结果 |
|---|---|
| `snapshot_sha_matches_meta` | PASS |
| `snapshot_sha_matches_grade_pins` | PASS |
| `ledger_contract_sha_matches_file` | PASS |
| `ledger_count_matches_contract` | PASS |
| `all_rows_pass` | PASS |
| `extra_rows_valid` | PASS |
| `no_empty_items` | PASS |
| `live_count_equals_snapshot_meta` | PASS |

行级判据：21 项正典 **21/21 PASS**，2 项附录 **2/2 PASS**；
最弱判据通过率 100%（无空项、无缺失路径）。

## ④ 对抗性复核（adversarial-review）

> 本节按 `adversarial-review` 技能要求：由同一执行者对自己的产物做独立挑战，
> 独立性的局限必须显式声明，结论分级给出。

### 4.1 被复核对象与身份

- 基线 commit：`96850c582`；工作树分支 `agent/m35548`；交付物：本文件 +
  `artifacts/capability_ledger_evidence_r165/`（`verify_evidence.py` / `evidence_matrix.json` / `stats.json` /
  `live_capabilities_raw.json` / `snapshot_meta.json`），文件 sha256 见 `stats.json` 与提交记录。
- 被复核的判断：21 项能力的证据等级、主证据路径、可复现判定。

### 4.2 独立性局限（必须声明）

1. **同一执行者**：等级采集、证据路径选择、复核器编写与本节挑战均由同一智能体完成，无第三方独立复核。
2. **等级不是本单重算的物理结论**：`grade` 来自平台 harness 工件（2026-12-14 生成）的
   `evidence` 字段，`verify_evidence.py` 做的是**绑定与一致性校验**，不是对 21 项端点重跑物理对标。
   因此「行 PASS」只证明「等级与快照/路径绑定成立」，不证明「物理精度成立」。
3. **快照离线**：本单未在线调用 `:8001` 端点重取数据；若平台工件更新，需重取快照并重跑本脚本。
4. **证据路径的语义强度不齐**：部分主证据是「判级报告」（如 OPENWATER、活性审计），部分只是
   「能力审计综述」（`capability_audit_v3_report.md`，覆盖多项），并非每项都有独立实验/解析对标。

### 4.3 已执行检查（scope / checks performed）

- 快照字节身份：sha256 重算与 `snapshot_meta.json` 一致（`snapshot_sha_matches_meta`）。
- 等级合法性与非空：枚举校验、空值检查。
- 快照重解析绑定：重新读盘提取等级与行内声明比对（防止手抄漂移）。
- 路径存在性：21+2 行的全部主证据路径逐条 `os.path.exists`。
- 覆盖一致性：契约 sha/条目数、注册表 23 vs 台账 21 vs 快照 22 差集。
- NOT_SUPPORTED 非空性：`ai.predict`（快照等级 NOT_SUPPORTED）有 2 条路径与原因；`methods.computation` 快照已由 NOT_SUPPORTED 升为 WITHHELD（57 条弱证据、无判决），两行均非空项。
- 负对照（人工注入失效）：副本中翻转 `calc.stability` 等级后单能力 `--check-only` 退出码 1，`grade_matches_pin` FAIL、全局 `snapshot_sha_matches_meta` FAIL（见 ⑦）。

### 4.4 按严重度排序的发现（findings + 证据 + 复现）

| 严重度 | 发现 | 证据 | 复现命令 |
|---|---|---|---|
| **HIGH** | 正典台账工件陈旧：`capability_ledger_resolved.json`（2026-11-01）与 2026-12-14 快照存在 5 项等级分歧 | 分歧项：calc.resistance, geometry.hydro_curves, knowledge.docs, ai.predict, misc.stubs | `python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --check-only | grep DIFFERS` |
| **HIGH** | 覆盖三源不一致：注册表 23 / 快照 22 / 正典台账 21 | 注册表缺口：optimizer.gopt.nsga2, ice.resistance.dem_straight_ahead | `python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --check-only` |
| **MED** | `audit_capabilities` 只读离线 harness 工件、不触发物理复算；等级可被上游静默改写 | 快照 sha256 绑定与 as_of 已入库，漂移需靠重跑检测 | `python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability calc.resistance --check-only` |
| **MED** | 快照字段 `registry_consistent=true` 与 `registry_level=WITHHELD` / `evidence=MOCK` 并存，语义歧义 | 见 `live_capabilities_raw.json#/capabilities/calc.resistance` | `python3 -c "import json;d=json.load(open('artifacts/capability_ledger_evidence_r165/live_capabilities_raw.json'));c=d['capabilities']['calc.resistance'];print(c['registry_consistent'],c['registry_level'],c['evidence'])"` |
| **LOW** | 部分能力主证据是综述文档而非单能力专属对标（dev.* / gov.stats / geometry.list_models） | 见 3.2 表主证据路径列 | `python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability gov.stats --check-only` |

### 4.5 未执行的检查（unknown / not_run，不得记为 passed）

- `not_run`：在线重调 `:8001` 端点做物理复算（不在本单半写范围；属各能力复核单）。
- `not_run`：由 21 项 `matched_reports` 逐篇重算等级（超本单预算；只做了快照绑定）。
- `not_run`：正典台账 `capability_ledger.json` 的 2026-11-01 对账本体重生成（需领域台账引擎与报告语料，
  本单 EDIT_WHITELIST 仅 docs/ 与 artifacts/）。
- `not_run`：跨仓（ship-performance-platform 仓内）端点级验证。
- 负对照注入实验未写成常驻测试（工作树白名单不含 tests/），仅由复核器自身可重跑验证。

### 4.6 被夸大的声明检查（overstated claims）

- 本文件**不**声明任何能力在本单被重新验证为 REAL；`REAL` 是快照工件里的既有等级。
- 「21 项一致率」只指**证据绑定与路径存在**，不指物理精度。
- `docs/capability_audit_v3_report.md` 表头日期写 `2025-11-16`（早于平台），时间戳可疑，
  仅作为存量综述引用，不作为判决性证据。

### 4.7 处置（disposition）与整改

**disposition = request changes**（本单交付物可验收，但台账链存在需要后续单修的缺陷）：

1. **HIGH｜正典台账工件陈旧**：`artifacts/capability_ledger/capability_ledger_resolved.json`（2026-11-01 生成）
   与 2026-12-14 快照存在 5 项等级分歧。消费方（`audit_capabilities` 的台账消费者、健康面）
   若读该文件会发布错误等级。整改：由台账引擎重生成并对齐（本单仅显式成行，未改台账本体）。
2. **HIGH｜覆盖三源不一致**：注册表 23 / 快照 22 / 正典台账 21。
   `optimizer.gopt.nsga2` 与 `ice.resistance.dem_straight_ahead` 已入注册表但未入正典台账；
   `ice.resistance.dem_straight_ahead` 未出现在 harness 快照（发布滞后）。整改：补台账并重发布 harness 工件。
3. **MED｜等级来源为离线工件**：`audit_capabilities` 工具仅读取 harness 工件，不触发计算；
   等级可被上游工件静默改写。整改：快照入库+sha 绑定（本单已做）并纳入漂移门。
4. **MED｜`registry_consistent` 语义歧义**：快照里 `registry_level=WITHHELD` 而 `evidence=MOCK` 时
   `registry_consistent` 仍为 `true`，无法区分「与注册表初值一致」和「与发布口径一致」。整改：字段文档化或改名。
5. **LOW｜证据路径强弱不齐**：多处 `dev.*` / `gov.stats` / `geometry.list_models` 主证据是综述文档，
   缺单能力专属对标。整改：逐项补单能力证据（并入能力复核队列）。

## ⑤ 注意点（坑 / 局限 / 适用范围）

- **不要用本文件的等级当物理验收结论**：它是「台账证据等级」的绑定与可复算层。
- **快照 sha 是硬绑定**：`live_capabilities_raw.json` 一经更新必须同步 `snapshot_meta.json` 并重跑 `--write-report`。
- **看待差异**：`live_vs_ledger=DIFFERS` 表示两份存量产物结论不同，本单只如实并列，不裁定谁对；
  读者以快照 as_of 更新的一侧为准并推动台账重生成。
- **NOT_SUPPORTED 不是空项**：`ai.predict` 有等级、2 条路径与原因；`methods.computation` 快照等级为 WITHHELD（57 条弱证据、无判决）。二者在
  `docs/m34582/P336W3_N05_closure_protocol.md` 中均有三问评估与理由码（ABANDON_NO_KPI），本单按快照实际等级入表。

## ⑥ 误差判定（关键量 vs 基准，显式回答「是否 <3%」）

本单为治理/台账证据链任务，**无物理参考量误差可对标**，因此不存在「数值误差 <3%」这一判据，
原因声明如下：

| 判据 | 基准 | 本单结果 | 是否 <3% |
|---|---|---|---|
| 行级机器判据通过率 | 21 项全 PASS（基准=验收判据） | 21/21（100%） | 是（0% 未通过） |
| 快照 sha256 绑定 | `snapshot_meta.json` 声明值 | 重算一致 | 是（0 字节偏差） |
| 主证据路径存在率 | 21 项全部声明路径 | 100.0% | 是（0% 缺失） |
| 物理量误差 | 无（本单不做物理复算） | N/A | 不适用（见上） |

**honest note**：等级本身（如 `calc.resistance=MOCK`）是上游台账对物理误差的判决，本单未复算其物理误差；
本单证明的是「该判决有等级、有路径、可被同一条命令独立复核」。

## ⑦ 复现与自检

```bash
# 1) 全量自检（不写盘）
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --check-only
# 2) 单能力复核
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --capability calc.stability --check-only
# 3) 重生成矩阵/统计/本文
python3 artifacts/capability_ledger_evidence_r165/verify_evidence.py --write-report
```

**负对照（改一个等级必报红，已实测）**：在副本里把 `live_capabilities_raw.json` 中
`calc.stability.evidence` 由 `REAL` 改为 `MOCK` 后运行单能力 `--check-only`，退出码 1，
`grade_matches_pin` = false 且全局 `snapshot_sha_matches_meta` = false。
等级既被 sha256 钉住，也被独立钉值表 `grade_pins.json` 钉住，静默漂移必现形。
