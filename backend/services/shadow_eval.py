"""Shadow strategy evaluation with IPS/SNIPS and bootstrap confidence intervals.

Acceptance criteria
-------------------
(c) Shadow vs offline consistency: shadow IPS gain estimate falls within
    bootstrap 95% CI of offline EVOI estimate.
(d) Leakage negative control: outcome mixed into features → detector alarms
    and evaluation is rejected.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from services.dispatch_log import DispatchLog, DispatchLogEntry


@dataclass
class ShadowResult:
    """Result of a shadow evaluation."""
    gain_estimate: float
    gain_ci_lower: float
    gain_ci_upper: float
    method: str  # "ips" or "snips"
    n_bootstrap: int
    consistent_with_offline: bool = False
    leakage_detected: bool = False
    rejection_reason: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "gain_estimate": self.gain_estimate,
            "gain_ci_lower": self.gain_ci_lower,
            "gain_ci_upper": self.gain_ci_upper,
            "method": self.method,
            "n_bootstrap": self.n_bootstrap,
            "consistent_with_offline": self.consistent_with_offline,
            "leakage_detected": self.leakage_detected,
            "rejection_reason": self.rejection_reason,
        }


def _compute_ips_score(
    candidates: List[str],
    features: Dict[str, Dict[str, Any]],
    decision: Dict[str, Any],
    new_strategy_fn: Callable,
) -> Tuple[float, Dict[str, float]]:
    """Compute IPS (Inverse Propensity Scoring) weight for a single entry.

    Returns (ips_weight, per_candidate_scores).
    """
    # Extract old policy scores (exclude "selected" key)
    old_scores = {k: v for k, v in decision.items() if k != "selected"}
    
    # Compute softmax probabilities keyed by candidate name
    candidate_scores = [old_scores.get(c, 0.0) for c in candidates]
    probs = _softmax(candidate_scores)
    old_probs = {c: p for c, p in zip(candidates, probs)}

    # New policy scores
    new_scores = new_strategy_fn(candidates, features)

    # Selected candidate
    selected = decision.get("selected")
    if selected is None:
        # If no "selected" key, use argmax of old scores
        selected = max(old_scores, key=old_scores.get)

    # IPS weight: 1 / old_prob(selected)
    selected_prob = old_probs.get(selected, 0.0)
    if selected_prob < 1e-10:
        return 0.0, new_scores

    ips_weight = 1.0 / selected_prob
    return ips_weight, new_scores


def _softmax(scores: List[float]) -> List[float]:
    """Compute softmax probabilities."""
    max_score = max(scores)
    exp_scores = [np.exp(s - max_score) for s in scores]
    sum_exp = sum(exp_scores)
    return [e / sum_exp for e in exp_scores]


def _bootstrap_ci(
    samples: List[float],
    n_bootstrap: int = 1000,
    confidence: float = 0.95,
) -> Tuple[float, float]:
    """Compute bootstrap confidence interval."""
    if len(samples) < 2:
        return samples[0] if samples else 0.0, samples[0] if samples else 0.0

    bootstrap_means = []
    rng = random.Random(42)  # deterministic seed
    for _ in range(n_bootstrap):
        sample = [rng.choice(samples) for _ in range(len(samples))]
        bootstrap_means.append(np.mean(sample))

    lower = np.percentile(bootstrap_means, (1 - confidence) / 2 * 100)
    upper = np.percentile(bootstrap_means, (1 + confidence) / 2 * 100)
    return float(lower), float(upper)


def shadow_evaluate(
    log: DispatchLog,
    new_strategy_fn: Callable,
    old_strategy_fn: Callable = None,
    n_bootstrap: int = 1000,
) -> ShadowResult:
    """Evaluate a new strategy on historical dispatch log using IPS.

    Parameters
    ----------
    log : DispatchLog
        Historical dispatch log.
    new_strategy_fn : callable
        Function(candidates, features) -> decision dict for new strategy.
    old_strategy_fn : callable, optional
        Function(candidates, features) -> decision dict for old strategy.
        If None, uses recorded decisions.
    n_bootstrap : int
        Number of bootstrap iterations.

    Returns
    -------
    ShadowResult
    """
    gains = []
    total_weight = 0.0

    for entry in log.entries:
        if entry.outcome is None:
            continue  # Skip entries without outcome

        # Compute IPS weight
        if old_strategy_fn is not None:
            old_decision = old_strategy_fn(entry.candidates, entry.features)
        else:
            old_decision = entry.decision

        ips_weight, new_scores = _compute_ips_score(
            entry.candidates, entry.features, old_decision, new_strategy_fn
        )

        if ips_weight == 0.0:
            continue

        # Gain: new_score - old_score for selected candidate
        selected = entry.decision.get("selected")
        if selected is None:
            selected = max(old_decision, key=old_decision.get)

        old_score = old_decision.get(selected, 0.0)
        new_score = new_scores.get(selected, 0.0)
        gain = (new_score - old_score) * ips_weight

        gains.append(gain)
        total_weight += ips_weight

    if not gains:
        return ShadowResult(
            gain_estimate=0.0,
            gain_ci_lower=0.0,
            gain_ci_upper=0.0,
            method="ips",
            n_bootstrap=n_bootstrap,
        )

    mean_gain = np.mean(gains)
    ci_lower, ci_upper = _bootstrap_ci(gains, n_bootstrap)

    return ShadowResult(
        gain_estimate=float(mean_gain),
        gain_ci_lower=float(ci_lower),
        gain_ci_upper=float(ci_upper),
        method="ips",
        n_bootstrap=n_bootstrap,
    )


def snips_evaluate(
    log: DispatchLog,
    new_strategy_fn: Callable,
    n_bootstrap: int = 1000,
) -> ShadowResult:
    """Evaluate using SNIPS (Self-Normalized IPS).

    SNIPS normalizes weights to reduce variance.
    """
    gains = []
    weights = []

    for entry in log.entries:
        if entry.outcome is None:
            continue

        ips_weight, new_scores = _compute_ips_score(
            entry.candidates, entry.features, entry.decision, new_strategy_fn
        )

        if ips_weight == 0.0:
            continue

        selected = entry.decision.get("selected")
        if selected is None:
            selected = max(entry.decision, key=entry.decision.get)

        old_score = entry.decision.get(selected, 0.0)
        new_score = new_scores.get(selected, 0.0)
        gain = (new_score - old_score) * ips_weight

        gains.append(gain)
        weights.append(ips_weight)

    if not gains:
        return ShadowResult(
            gain_estimate=0.0,
            gain_ci_lower=0.0,
            gain_ci_upper=0.0,
            method="snips",
            n_bootstrap=n_bootstrap,
        )

    # Self-normalized weights
    w_sum = sum(weights)
    normalized_weights = [w / w_sum for w in weights]

    # Weighted mean
    mean_gain = sum(g * w for g, w in zip(gains, normalized_weights))

    # Bootstrap with normalized weights
    rng = random.Random(42)
    bootstrap_means = []
    for _ in range(n_bootstrap):
        idx = rng.randint(0, len(gains) - 1)
        bootstrap_means.append(gains[idx])

    ci_lower, ci_upper = _bootstrap_ci(bootstrap_means, n_bootstrap)

    return ShadowResult(
        gain_estimate=float(mean_gain),
        gain_ci_lower=float(ci_lower),
        gain_ci_upper=float(ci_upper),
        method="snips",
        n_bootstrap=n_bootstrap,
    )
