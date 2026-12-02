#!/usr/bin/env python3
"""board-audit m29483：m29250 (FEAT-AGENT-HARNESS) 交差审计 verdict 落表。

级别=L4（功能实质=基准验证：完整算例+误差分析+可复现，全部经审计独立复算）。
evidence 键=gate 机器复核契约（impl_files/entry/run_artifacts/tests/integration_callers/
benchmark/repro_cmd/external_anchor），值=真实指针。
"""
import json
import subprocess
import sys

MISSION_ID = 29483
LEVEL = 4

evidence = {
    "impl_files": [
        "tools/context_package/loop.py",
        "tools/context_package/loop_e2e.py",
    ],
    "entry": "tools/context_package/loop_e2e.py",
    "run_artifacts": [
        "docs/m29250/runs/memory_loop_e2e/e2e_20261202T154057Z.json",
        "docs/m29250/runs/memory_loop_e2e/2026-12-02.citations.jsonl",
        "docs/m29250/recompute_timeline.out",
    ],
    "tests": [
        "tests/test_context_package_loop.py（审计独立重跑 2026-12-02：12 passed, 1 skipped, 0.32s，与被审单声明一致）",
        "test_failure_signals_new_nested_evidence_checks（回归锁1：新流量嵌套 evidence.checks 形态）",
        "test_failure_signals_old_top_level_checks_unchanged（回归锁2：旧顶层 checks 形态不变）",
        "test_failure_signals_no_signal_falls_back_to_status（回归锁3：无信号回落 status）",
    ],
    "integration_callers": [
        "backend/api/tensor_missions.py:1318 (start 端点 → _memory_loop_start → tools.context_package.loop.on_mission_start，注入钩子)",
        "backend/api/tensor_missions.py:1603,1671 (complete 端点 → _memory_loop_complete → on_mission_complete，写入/命中/下游钩子)",
        "live 证据：knowledge_injections 在 15:40:57 快照后仍有生产引用 16:22:15/16:49:06（cited_count 17→19，审计独立 SQL 复核）——生产钩子在跑，非仅代码存在",
    ],
    "benchmark": {
        "registered_case": ("none: SELECT case_name,metric,tolerance FROM tensor_benchmark_cases "
                            "WHERE anchor_slug='FEAT-AGENT-HARNESS' → 0 行（全表 215 行，无本锚）→ 正式基准裁判无 ref/tolerance 行"),
        "ref_source": ("独立第二实现路径=纯 SQL 复算（docs/m29250/recompute_timeline.sql，7 条 SELECT、0 写语句，零 Python）；"
                       "ref=被审单证据 JSON 值，got=SQL 复算值"),
        "delivered_ref_vs_got": {
            "write_to_inject_s": {"ref": 4136.0, "got": 4135.72, "dev": "0.28s (0.007%)", "pass": True},
            "first_injected_at": {"ref": "2026-12-02T06:32:00", "got": "2026-12-02T06:32:00", "dev": "0s", "pass": True},
            "inject_to_first_cite_s": {"ref": 14253.0, "got": 14253.0, "dev": "0s", "pass": True},
            "injection_rows": {"ref": 26, "got": 26, "dev": "0", "pass": True},
            "cited_count_at_snapshot": {"ref": 17, "got": 17, "dev": "0（现值 19=快照后 2 条生产引用，非误差）", "pass": True},
        },
        "formal_benchmark_judged": False,
        "auditor_rerun": "审计 2026-12-02 重跑 recompute_timeline.sql rc=0、67 行；与被审快照逐值一致（唯一差异=快照后生产引用 16:22:15/16:49:06，时间戳严格晚于快照，符合活库语义）",
    },
    "repro_cmd": ("psql -f docs/m29250/recompute_timeline.sql（只读：7 SELECT/0 写；审计实测 rc=0，"
                  "快照值逐值复现；入口复现 python -m tools.context_package.loop_e2e --help rc=0）"),
    "external_anchor": "none（机制接线单，无文献/实验误差对照）→ L5 不主张",
    "report": "tensor_reports id=26612（mission_id=29250；审计核六段齐全 ①②③④⑤⑥，§⑥ 显式声明无外部数值基准并给 ref vs got 偏差表）",
    "impl_file_notes": (
        "loop.py=812 行真实现（write_lesson/inject/cite/timeline/coverage，on_mission_start:578/on_mission_complete:591）；"
        "loop_e2e.py=174 行真实流量四环 E2E 入口（python -m tools.context_package.loop_e2e --out <dir> --phase pre-deploy，"
        "审计实测 --help rc=0）；e2e_20261202T154057Z.json=25303 B 四环证据 JSON（ring1 m28940/ring2 injected=true+package_sha256/"
        "ring3 hits+shared_terms/ring4 citation_line）；recompute_timeline.out=67 行四环表+行+时刻原文快照。"
    ),
    "level_rationale": (
        "L4: 完整算例=真实流量四环 E2E（m28940 failed → 教训 negk:loop:28940 → 26 注入行 → cited_count=17 → used_in_step）；"
        "误差分析=证据 JSON vs 独立纯 SQL 复算，write_to_inject 4136.0 vs 4135.72s（0.007%<3%），其余 0 偏差；"
        "可复现=repro_cmd 审计重跑 rc=0 且快照值逐值复现。L3 全部满足（真代码 812+174 行非占位、入口可执行、"
        "run_artifacts 在 main 工作树、生产钩子 backend/api/tensor_missions.py:1318/1603/1671 真调用且活库仍在产引用）。"
        "非 L5：无外部文献/实验锚。"
    ),
    "findings": {
        "F1_no_benchmark_case": (
            "tensor_benchmark_cases 对 anchor_slug='FEAT-AGENT-HARNESS' 0 行 → 正式基准裁判缺位（全表 215 行无本锚）。"
            "本单 L4 判据按被审单冻结验收标准（L4=benchmark ref vs got 数值对照+repro_cmd，acceptance_criteria_integrity=verified）"
            "以独立纯 SQL 复算为参考实现裁定，非外部注册基准；建议注册 case（case_name=memory_loop_4ring_timeline, "
            "metric=write_to_inject_s, ref=4135.72, tolerance=1%）补正式裁判行。不阻塞 L4 消账。"
        ),
        "F2_hit_rate_label": (
            "报告 §③ 'hit_rate=0.64（11 命中 / 17 注入行）' 分母标注不精确：17=kb 行 cited_count（引用事件数），"
            "注入行共 26 行（11 行被引用=0.423 行口径）；hit_rate=11/17=0.647 算术自洽，底层数字全部可在 DB 复核，"
            "属标注瑕疵非数据造假。非阻塞。"
        ),
        "F3_coverage_live_drift": (
            "覆盖率 322/370=0.8703（报告）vs 323/370=0.8730（快照 .out）差 1 单=报告生成与快照时刻间活库新增；"
            "审计重跑时当日口径已漂移至 537/535=1.0037（分母<分子=当日完结单口径的已知语义，报告 §⑤.3 已声明首日口径不宜跨日比）。非缺陷。"
        ),
    },
}

sql_ev = json.dumps(evidence, ensure_ascii=False)
sql = (
    "INSERT INTO tensor_maturity_verdicts (repo, scope, mission_id, level, evidence, verdict_by) VALUES "
    "('TensorPlatform', 'm29250 FEAT-AGENT-HARNESS', %d, %d, $json$%s$json$::jsonb, 'board-audit') "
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
    ["runuser", "-u", "postgres", "--", "psql", "-d", "tensorplatform", "-tA", "-F", "|", "-c",
     "SELECT id,repo,scope,mission_id,level,verdict_by,gate_state,gate_level "
     "FROM tensor_maturity_verdicts WHERE mission_id=29483 ORDER BY id DESC LIMIT 3"],
    capture_output=True, text=True)
print("回读校验:")
print(chk.stdout.strip())
