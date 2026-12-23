"""Backtest (criterion G7): validate the diagnoser on a larger withheld set.

The diagnoser is a deterministic rule, so its accuracy is only meaningful if it
is measured against a *known* ground truth and shown to beat a chance baseline.
This module:

1. builds ``n_per_class`` synthetic withheld/ok reports per gap type (48 by
   default -- the "40+ historical terminal-state tickets" stand-in, generated
   with the same builder that defines the G1 ground truth);
2. runs the diagnoser and reports overall accuracy plus per-class
   precision / recall;
3. runs the **shuffled-label negative control**: the diagnoser's "is this a
   gap?" score is compared against *randomised* labels.  Because the score is
   binary, a single shuffle is a noisy AUC estimate, so the control reports the
   *mean* AUC over many shuffles, which converges to the chance level (0.5) by
   symmetry.  If the true-label AUC were also ~0.5 the diagnoser would be
   indistinguishable from a coin flip; the gap between the two is the evidence
   it is actually reading the report.

Zero domain semantics: every name is synthetic.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List, Sequence, Tuple

from .diagnose import (GAP_INCOMPLETE_PROVENANCE, GAP_MISSING_ARM, GAP_OK,
                       GAP_UNDECLARED_TOLERANCE, GAP_TYPES, diagnose)
from .registry import ArmsRegistry
from .synthetic import (DEFAULT_FAMILIES, DEFAULT_QUANTITIES, default_registry,
                        make_report)

__all__ = ["auc", "run_backtest"]

_CLASSES = (GAP_MISSING_ARM, GAP_INCOMPLETE_PROVENANCE, GAP_UNDECLARED_TOLERANCE, GAP_OK)


def auc(scores: Sequence[float], labels: Sequence[int]) -> float:
    """Rank-based AUC: P(score_pos > score_neg) + 0.5 * P(tie)."""
    pos = [s for s, l in zip(scores, labels) if l == 1]
    neg = [s for s, l in zip(scores, labels) if l == 0]
    if not pos or not neg:
        return 0.5
    wins = 0.0
    for sp in pos:
        for sn in neg:
            if sp > sn:
                wins += 1.0
            elif sp == sn:
                wins += 0.5
    return wins / (len(pos) * len(neg))


def _cells() -> List[Tuple[str, str]]:
    return [(f, q) for f in DEFAULT_FAMILIES for q in DEFAULT_QUANTITIES]


def _build_reports(n_per_class: int) -> List[Dict[str, Any]]:
    """One report per (class, cell-cycle); the target cell carries the class."""
    cells = _cells()
    reports: List[Dict[str, Any]] = []
    for cls in _CLASSES:
        for i in range(n_per_class):
            fam, qty = cells[i % len(cells)]
            reports.append({
                "report": make_report(target_family=fam, target_quantity=qty,
                                      gap_type=cls),
                "true": cls,
                "target": (fam, qty),
            })
    return reports


def _predict(report: Dict[str, Any], registry: ArmsRegistry,
             target: Tuple[str, str]) -> str:
    for gap in diagnose(report, registry):
        if (gap.family, gap.quantity) == target:
            return gap.gap_type
    raise LookupError(f"no diagnosis for target cell {target}")


def _shuffled_auc(scores: Sequence[float], labels: Sequence[int],
                  n_shuffles: int, seed: int) -> Dict[str, float]:
    """Mean AUC over ``n_shuffles`` random label permutations (chance control)."""
    rng = random.Random(seed)
    base = list(labels)
    vals: List[float] = []
    for _ in range(n_shuffles):
        shuffled = base[:]
        rng.shuffle(shuffled)
        vals.append(auc(scores, shuffled))
    mean = sum(vals) / len(vals)
    var = sum((v - mean) ** 2 for v in vals) / len(vals)
    return {"mean": mean, "std": var ** 0.5, "n_shuffles": n_shuffles}


def run_backtest(n_per_class: int = 12, seed: int = 0,
                 n_shuffles: int = 200) -> Dict[str, Any]:
    """Run the G7 backtest; return accuracy, per-class P/R, and the AUC control."""
    registry = ArmsRegistry(default_registry())
    items = _build_reports(n_per_class)

    preds = [_predict(it["report"], registry, it["target"]) for it in items]
    trues = [it["true"] for it in items]

    correct = sum(1 for p, t in zip(preds, trues) if p == t)
    accuracy = correct / len(items)

    per_class: Dict[str, Dict[str, float]] = {}
    for cls in _CLASSES:
        tp = sum(1 for p, t in zip(preds, trues) if p == cls and t == cls)
        fp = sum(1 for p, t in zip(preds, trues) if p == cls and t != cls)
        fn = sum(1 for p, t in zip(preds, trues) if p != cls and t == cls)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        per_class[cls] = {"precision": precision, "recall": recall,
                          "support": sum(1 for t in trues if t == cls)}

    # binary "is it a gap (non-ok)?" task for the AUC control
    is_gap_score = [1.0 if p != GAP_OK else 0.0 for p in preds]
    is_gap_true = [1 if t != GAP_OK else 0 for t in trues]
    auc_true = auc(is_gap_score, is_gap_true)

    control = _shuffled_auc(is_gap_score, is_gap_true, n_shuffles, seed)
    auc_shuffled = control["mean"]

    return {
        "n_reports": len(items),
        "n_per_class": n_per_class,
        "accuracy": accuracy,
        "n_correct": correct,
        "per_class": per_class,
        "auc_true_labels": auc_true,
        "auc_shuffled_labels": auc_shuffled,
        "auc_shuffled_std": control["std"],
        "auc_shuffles": control["n_shuffles"],
        "negative_control_at_chance": abs(auc_shuffled - 0.5) <= 0.05,
        "diagnoser_beats_chance": auc_true > auc_shuffled + 0.1,
    }
