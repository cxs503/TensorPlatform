#!/usr/bin/env python3
"""m29078（board-audit）：把 m8637 (FEAT-OSS-PLAYBOOK) 交差核验判级写入 tensor_maturity_verdicts。

判级 = L3（系统集成：机器块校验器/五步度量门已接入平台 OSS→知识→改进工作流，
被下游 SPH 域单 m8684 的 lammps_sph_multiphase_report 真实 import 调用）。
L4 不授予：tensor_benchmark_cases 对 anchor_slug='FEAT-OSS-PLAYBOOK' 0 行（基准裁判缺位）。
L5 不主张：无外部文献/实验锚（纯流程正典化）。

本脚本只做 INSERT + 回读校验；证据全部为真实指针（文件:行号/工件路径/测试名/PR#）。
"""
from __future__ import annotations

import json
import subprocess
import sys

LEVEL = 3
MISSION_ID = 29078  # 本审计单

evidence = {
    "entry": "/root/tp-agent/work/m29078/docs/oss-to-tk-playbook.md",
    "impl_files": [
        "/root/tp-agent/work/m29078/tools/oss_inventory/machine_blocks.py",
        "/root/tp-agent/work/m29078/tools/oss_inventory/playbook_metrics.py",
        "/root/tp-agent/work/m29078/tools/oss_inventory/plot_playbook_metrics.py",
        "/root/tp-agent/work/m29078/docs/oss-to-tk-playbook.md",
    ],
    "tests": [
        "tests/tools/test_oss_playbook.py::test_parse_counts_and_fields",
        "tests/tools/test_oss_playbook.py::test_parse_wrapped_continuation_is_tolerated",
        "tests/tools/test_oss_playbook.py::test_violations_for_vocabulary_and_pointer_drift",
        "tests/tools/test_oss_playbook.py::test_missing_repo_shape_and_duplicate_keys",
        "tests/tools/test_oss_playbook.py::test_slug_classification",
        "tests/tools/test_oss_playbook.py::test_cli_strict_exit_codes",
        "tests/tools/test_oss_playbook.py::test_compute_metrics_shape_and_values",
        "tests/tools/test_oss_playbook.py::test_gates_and_strict_exit_use_thresholds",
        "tests/tools/test_oss_playbook.py::test_metrics_zero_rows_do_not_divide_by_zero",
        "本单实跑: cd /root/tp-agent/work/m29078 && python3 -m pytest tests/tools/test_oss_playbook.py -q → 9 passed, 1 warning, 0.20s",
    ],
    "integration_callers": [
        "tools/oss_inventory/lammps_sph_multiphase_report.py:29 (m8684, SPH 域) — from tools.oss_inventory.machine_blocks import parse_text, summarise, validate；本单实测 import 成功",
        "docs/oss_inventory/OSS-INV-lammps-sph-multiphase.md:105 — '过平台校验器 python -m tools.oss_inventory.machine_blocks --strict（0 违规）'",
        "docs/oss_inventory_sph/2026-11-09_SPHinXsys_deep_dive.md:182 — 'tools.oss_inventory.machine_blocks 契约，--strict 校验通过'",
        "docs/oss_inventory/family-set-v1/REPORT.md:608 — 'FEAT-OSS-PLAYBOOK … 可抽成跨域套路（DG/SPH 复用）'",
    ],
    "benchmark": {
        "registered_case": (
            "none: SELECT case_name,metric,tolerance FROM tensor_benchmark_cases "
            "WHERE anchor_slug='FEAT-OSS-PLAYBOOK' → 0 行（表内 60+ anchor_slug，无 FEAT-OSS-PLAYBOOK）"
        ),
        "ref_source": "正典自设四门限（docs/oss-to-tk-playbook.md §3/§6）：deep_dive_ratio≥0.70、"
                      "anchored_ratio≥0.50、pointer_ratio≥0.80、consumed_anchor_ratio≥0.30；"
                      "非外部注册基准，属流程自洽判据",
        "delivered_ref_vs_got": {
            "deep_dive_ratio": {"ref": 0.70, "got": 0.75, "tol": ">=0.70", "pass": True},
            "anchored_ratio": {"ref": 0.50, "got": 0.1122, "tol": ">=0.50", "pass": False},
            "pointer_ratio": {"ref": 0.80, "got": 0.9694, "tol": ">=0.80", "pass": True},
            "consumed_anchor_ratio": {"ref": 0.30, "got": 0.3333, "tol": ">=0.30", "pass": True},
        },
        "doc_claims_self_consistency": "13/13 ALL_OK（artifacts/oss_playbook/doc_claims_check.txt，误差 0%）",
        "formal_benchmark_judged": False,
    },
    "repro_cmd": (
        "docs/oss-to-tk-playbook.md §5 四条只读复现命令；本单全部实测可执行："
        "① python -m tools.oss_inventory.machine_blocks docs/oss_inventory → 190 块/16 OSS-INV+174 OSS-SOL；"
        "② python -m tools.oss_inventory.playbook_metrics --psql … → 四门限输出（当前库态 33 仓/458 条）；"
        "③ python -m tools.oss_inventory.plot_playbook_metrics → docs/oss_playbook_metrics.png (2100x616)；"
        "④ python -m pytest tests/tools/test_oss_playbook.py -q → 9 passed"
    ),
    "external_anchor": "none（无文献/实验误差对照；纯流程正典化+度量工具）→ L5 不主张",
    "report": "tensor_reports id=9945（mission_id=8637, scenario_key=oss-playbook, 六段齐全：①案例②方法③结果④图⑤注意⑥误差判定）",
    "run_artifacts": [
        "git a75a00da7:artifacts/oss_playbook/metrics_2026-11-09.json（1519 B，四门限+五步度量，本单已逐字段核验）",
        "git a75a00da7:artifacts/oss_playbook/doc_claims_check.txt（13/13 ALL_OK）",
        "git a75a00da7:artifacts/oss_playbook/build_report.py",
        "git a75a00da7:artifacts/oss_playbook/post_report.py",
        "注：artifacts/ 被门禁滤除（'4 个文件被门禁滤除'，commit 38f03f440），仅存于 git 历史，符合 'artifacts 不上 GitHub' 规则",
    ],
    "level_rationale": (
        "L3: 真代码（machine_blocks.py 块解析/校验、playbook_metrics.py 五步度量+四门限、plot_playbook_metrics.py 出图）"
        "输入→计算→输出全链路实测可跑；pytest 9 passed（合成域中立夹具）；"
        "机器块校验器被下游 SPH 域单 m8684 的 lammps_sph_multiphase_report.py:29 真实 import 调用（平台 OSS 工作流集成）。"
        "非 L4：tensor_benchmark_cases 对 FEAT-OSS-PLAYBOOK 0 行（基准裁判缺位），且四门限为流程自洽判据非外部注册基准；"
        "anchored_ratio 门限 0.1122<0.50 为诚实 FAIL（设计意图：门限对存量债不放水，v1 后要求增量锚点化），非缺陷。"
        "非 L5：无外部文献/实验锚。"
    ),
    "findings": {
        "F1_no_benchmark_case": (
            "tensor_benchmark_cases 对 anchor_slug='FEAT-OSS-PLAYBOOK' 0 行 → 基准裁判缺位，"
            "L4 无法机器判；建议注册 case（四门限度量, tol=门限本身）。不阻塞 L3 消账。"
        ),
        "F2_artifacts_not_on_disk": (
            "artifacts/oss_playbook/* 仅存于 git 历史（commit a75a00da7），被门禁从 'matured' 交付滤除"
            "（commit 38f03f440），当前工作树无该目录；符合 'artifacts 不上 GitHub' 规则，"
            "但意味着 run_artifacts 需从 git 历史取回而非直接读盘。"
        ),
        "F3_metrics_snapshot_semantics": (
            "metrics_2026-11-09.json 为 2026-11-09 只读快照（32 仓/196 条）；当前库态（2026-12-02）"
            "已增长至 33 仓/458 条，复现命令输出与快照不同——正典 §6 已声明 '引用条数必须带时间戳'，"
            "属预期语义非缺陷。"
        ),
        "F4_plot_cjk_font": (
            "plot_playbook_metrics.py 出图时 DejaVu Sans 缺 CJK 字形（中文标签显示为方框），"
            "仅影响图面美观不影响数据；建议后续换 CJK 字体。"
        ),
    },
}

sql_ev = json.dumps(evidence, ensure_ascii=False)
sql = (
    "INSERT INTO tensor_maturity_verdicts (repo, scope, mission_id, level, evidence, verdict_by) VALUES "
    "('TensorPlatform', 'm8637 FEAT-OSS-PLAYBOOK', %d, %d, $json$%s$json$::jsonb, 'board-audit') "
    "ON CONFLICT (repo, scope, verdict_by) DO UPDATE SET "
    "level=EXCLUDED.level, evidence=EXCLUDED.evidence, mission_id=EXCLUDED.mission_id "
    "RETURNING id, gate_state, gate_level"
    % (MISSION_ID, LEVEL, sql_ev)
)
r = subprocess.run(
    ["runuser", "-u", "postgres", "--", "psql", "-d", "tensorplatform",
     "-v", "ON_ERROR_STOP=1", "-tAc", sql],
    capture_output=True, text=True)
print("rc=", r.returncode, r.stdout.strip(), r.stderr.strip()[:400])
if r.returncode != 0:
    sys.exit(1)

chk = subprocess.run(
    ["runuser", "-u", "postgres", "--", "psql", "-d", "tensorplatform", "-tAc",
     "SELECT id,repo,scope,mission_id,level,verdict_by,gate_state FROM tensor_maturity_verdicts "
     "WHERE mission_id=29078 ORDER BY id DESC LIMIT 3"],
    capture_output=True, text=True)
print("回读校验:")
print(chk.stdout.strip())
