#!/usr/bin/env python3
"""Build /tmp/report.json for m32088 (zero hand-copy: numbers from results.json)."""
import base64
import json
from pathlib import Path

HERE = Path("/root/tp-agent/work/m32088/papers/agent-orchestration")
d = json.loads((HERE / "results.json").read_text())
pop, vc, dur, md, rw, eff = (d[k] for k in
    ("population", "verdict_counts", "durations_h", "model_diversity", "rework_loop", "efficiency"))
ps = eff["p_scenarios"]
t_S, t_V, t_rw = dur["orig_median"], dur["revar_median"], rw["rework_median_h"]
p = d["defect_escape_rate_p"]
q = eff["q_self_verify_reliable"]
R = eff["R2_cost_per_trusted"]
n_pairs = pop["pairs_usable"]
p_be = (1.20 * (t_S + t_V) - t_S) / (t_rw + 1.20 * (t_S + t_V))

def fig(name, caption):
    b = base64.b64encode((HERE / "figures" / name).read_bytes()).decode()
    return {"name": name, "caption": caption, "png_base64": b}

figures = [
    fig("fig1_verdict_composition.png",
        f"Independent re-verification verdict composition (n={n_pairs} usable pairs): "
        f"CONFIRM {vc['confirm']} ({vc['confirm']/n_pairs*100:.1f}%), OVERTURN {vc['overturn']} "
        f"({vc['overturn']/n_pairs*100:.1f}%), AMBIGUOUS {vc['ambiguous']} ({vc['ambiguous']/n_pairs*100:.1f}%)."),
    fig("fig2_breakeven.png",
        f"Efficiency ratio R(p) vs defect-escape rate p. Break-even p*={p_be*100:.1f}%; "
        f"observed p={p*100:.2f}% gives R={R:.3f} (criterion R>1.20 not met)."),
    fig("fig3_cost_decomposition.png",
        f"Wall-clock hours per trusted deliverable: Arm S (single-model) = "
        f"{(t_S + p*t_rw)/q:.2f} h vs Arm M (multi-model) = {t_S + t_V:.2f} h."),
]

markdown = f"""# m32088 — Single-Model Baseline vs Multi-Model Collaboration (Ledger Evidence)

## 1. Case introduction

Platform-internal measurement task (no physics simulation): the "case" is the
TensorPlatform mission ledger itself. Population = the benchmark line
(goal contains "benchmark专项"): **{pop['benchmark_line_total']} missions**, of which
{pop['revar_missions']} are independent re-verification missions (goal contains "独立复核")
and {pop['non_revar_missions']} are worker missions. The platform's evidence discipline
makes a benchmark verdict "trusted" only after an independent re-verification
(usually a different model) re-runs the benchmark and re-adjudicates — a natural
two-arm comparison:

| Arm | Orchestration | n usable pairs |
|---|---|---|
| S (single-model baseline) | one LLM works **and** self-verifies | {n_pairs} |
| M (multi-model collaboration) | worker model + independent verifier model | {n_pairs} |

Key parameters (all from `tensor_dev_missions`, zero hand-copy):

| Quantity | Value |
|---|---|
| t_S worker wall-clock (median) | {t_S:.3f} h |
| t_V verifier wall-clock (median) | {t_V:.3f} h |
| t_rework rework-loop (median, n={rw['n_overturn_with_rework_observed']}) | {t_rw:.3f} h |
| model diversity (verifier ≠ worker) | {md['pairs_diff_model']}/{n_pairs} = {md['frac_diff_model']*100:.1f}% |
| defect-escape rate p (clear cases) | {p*100:.2f}% ({vc['overturn']}/{vc['confirm']+vc['overturn']}) |

## 2. Method

1. `analysis.py` pulls all benchmark-line missions via psql (psycopg2 is a stub
   in this sandbox); each re-verification is paired with its worker mission by
   the m-id in the goal text. {pop['pairs_matched']}/{pop['revar_missions']} matched, {n_pairs} usable.
2. Verdict classification (CONFIRM/OVERTURN/AMBIGUOUS) by strict auditable
   regex; **all {vc['overturn']} OVERTURN cases manually audited** (7 genuine, 1 false
   positive from a sensitivity probe); samples of CONFIRM/AMBIGUOUS audited.
3. Pre-registered metric: cost per trusted deliverable incl. expected rework:
   C_S=(t_S+p·t_rework)/q, C_M=t_S+t_V, R=C_S/C_M; criterion R>1.20.
4. Reproduce: `python3 analysis.py && python3 make_report.py` (papers/agent-orchestration/).

## 3. Computed results (program-injected)

| Verdict | n | fraction |
|---|---|---|
| CONFIRM | {vc['confirm']} | {vc['confirm']/n_pairs*100:.1f}% |
| OVERTURN | {vc['overturn']} | {vc['overturn']/n_pairs*100:.1f}% |
| AMBIGUOUS | {vc['ambiguous']} | {vc['ambiguous']/n_pairs*100:.1f}% |

Defect-escape rate scenarios: p_low={ps['p_low_excl_fp']*100:.2f}% (excl. 1 FP),
p_mid={ps['p_mid_clear_only']*100:.2f}% (primary), p_high={ps['p_high_all_ambiguous_overturn']*100:.2f}%
(all ambiguous as overturn).

| Metric | Value | Criterion | Met? |
|---|---|---|---|
| R = C_S/C_M | **{R:.3f}** | R > 1.20 | **NO** |
| C_S (h per trusted) | {(t_S + p*t_rw)/q:.3f} | — | — |
| C_M (h per trusted) | {t_S + t_V:.3f} | — | — |
| break-even p* | {p_be*100:.1f}% | observed {p*100:.2f}% | far below |

## 4. Figures

No field-quantity contour plots: this is a pure ledger-analysis task (no PDE
solution, no spatial field). The three figures below are the result figures:
verdict composition, break-even analysis, cost decomposition (see embedded).

## 5. Caveats

- Benchmark line is a low-defect "leaf" family; p and t_rework are family-specific.
- t_rework median from only {rw['n_overturn_with_rework_observed']} observed reworks; downstream cascade not included.
- Wall-clock hours, not tokens; verifier price per hour not accounted.
- Re-verification is sequential (no parallelism credit).
- p_V (verifier's own miss rate) assumed 0 → R is an upper bound for Arm M.

## 6. Error judgement

| Key quantity | Value | Baseline | Error | <3%? |
|---|---|---|---|---|
| R | {R:.3f} | criterion 1.20 | {abs(R-1.20)/1.20*100:.1f}% below | N/A (criterion, not a measurement) |
| p | {p*100:.2f}% | none (platform-internal) | — | N/A (no baseline; declared) |
| t_S / t_V | {t_S:.3f} / {t_V:.3f} h | none (ledger medians) | — | N/A (no baseline; declared) |

**Explicit answer**: R is a computed ratio, not a measurement against an
external reference, so "<3% error" does not apply; the only external reference
is the criterion R>1.20, which is **not met** (R={R:.3f}). p, t_S, t_V have no
external baseline (declared above).

## 7. Conclusion

On the benchmark line, multi-model collaboration (independent re-verification)
is **not** more efficient than single-model self-verification: R={R:.3f}
(multi-model {abs(1-R)*100:.0f}% less efficient). Break-even requires p>{p_be*100:.0f}%, far above the
observed {p*100:.2f}%. Multi-model becomes worthwhile for high-defect-rate task
families, expensive rework loops, or parallel verification. Honest negative
result for this family; evidence pack committed to
papers/agent-orchestration/evidence_pack.md.
"""

payload = {
    "title": "m32088 单模型 baseline 对比：多模型协同效率台账实测（benchmark 线，R=0.537，判据未达）",
    "summary": (
        f"在 TensorPlatform 任务台账 benchmark 线（{pop['benchmark_line_total']} 单、{n_pairs} 可用配对）上"
        f"实测单模型自验证 vs 多模型独立复核：缺陷逃逸率 p={p*100:.2f}%，"
        f"每可信交付物成本比 R={R:.3f}（多模型反而低效 {abs(1-R)*100:.0f}%），判据 R>1.20 未达；"
        f"盈亏平衡需 p>{p_be*100:.0f}%。诚实负面结果，工件 papers/agent-orchestration/evidence_pack.md。"
    ),
    "scenario_key": "agent-orchestration-single-vs-multi-baseline",
    "mission_id": 32088,
    "tags": ["agent-orchestration", "multi-model", "baseline", "evidence-pack", "honest-negative"],
    "markdown": markdown,
    "figures": figures,
}
Path("/tmp/report.json").write_text(json.dumps(payload, ensure_ascii=False))
print("report.json bytes:", Path("/tmp/report.json").stat().st_size)
