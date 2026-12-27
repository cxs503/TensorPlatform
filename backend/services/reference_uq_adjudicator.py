"""Reference-uncertainty floor adjudicator.

Pure function: input (threshold, u_ref, k) → verdict + explanation.

Decision logic:
  - u_ref is None (missing) → GAP (never default to 0)
  - u_ref * k > threshold → UNACHIEVABLE (uncertainty floor exceeds threshold)
  - u_ref * k <= threshold → PASS (criterion structurally achievable)

This is domain-neutral: no ship-domain vocabulary lives here.
All domain semantics are injected via API payloads / external artifacts.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from numbers import Real
from typing import Optional


@dataclass(frozen=True)
class AdjudicatorResult:
    verdict: str  # "PASS" | "UNACHIEVABLE" | "GAP"
    threshold: float
    u_ref: Optional[float]
    k: int
    effective_floor: Optional[float]
    explanation: str

    def as_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "threshold": self.threshold,
            "u_ref": self.u_ref,
            "k": self.k,
            "effective_floor": self.effective_floor,
            "explanation": self.explanation,
        }


def _finite_real(value: object) -> bool:
    """Accept real magnitudes, not booleans or unrepresentable numbers."""
    if isinstance(value, bool) or not isinstance(value, Real):
        return False
    try:
        return isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return False


def adjudicate(
    threshold: float,
    u_ref: Optional[float],
    k: int = 2,
) -> AdjudicatorResult:
    """Judge whether a criterion is achievable given the uncertainty floor.

    Args:
        threshold: Acceptance threshold (absolute value).
        u_ref: Reference uncertainty. None means missing → GAP.
        k: Coverage factor (default 2 for ~95% confidence).

    Returns:
        AdjudicatorResult with verdict and explanation.
    """
    # NaN compares false in both directions; infinities are not evidence.
    # Never let a non-finite input reach the feasibility comparison.
    if not _finite_real(threshold) or (u_ref is not None and not _finite_real(u_ref)):
        return AdjudicatorResult(
            verdict="GAP",
            threshold=threshold,
            u_ref=u_ref,
            k=k,
            effective_floor=None,
            explanation="Invalid or non-finite threshold or reference uncertainty; finite real evidence is required.",
        )

    # Match the existing API coverage-factor domain (integer 1..6).
    # Negative magnitudes and invalid factors are missing usable evidence.
    if threshold < 0 or (u_ref is not None and u_ref < 0) or type(k) is not int or not 1 <= k <= 6:
        return AdjudicatorResult(
            verdict="GAP",
            threshold=threshold,
            u_ref=u_ref,
            k=k,
            effective_floor=None,
            explanation="Nonnegative magnitudes and an integer coverage factor in [1, 6] are required.",
        )

    # Rule 1: u_ref missing → GAP (never default to 0)
    if u_ref is None:
        return AdjudicatorResult(
            verdict="GAP",
            threshold=threshold,
            u_ref=None,
            k=k,
            effective_floor=None,
            explanation=(
                f"u_ref is missing for this criterion. "
                f"Cannot judge achievability without reference uncertainty. "
                f"threshold={threshold}, k={k}. "
                f"Action: register u_ref via reference_anchors API."
            ),
        )

    # Rule 2: effective floor = u_ref * k
    effective_floor = u_ref * k
    if not _finite_real(effective_floor):
        return AdjudicatorResult(
            verdict="GAP",
            threshold=threshold,
            u_ref=u_ref,
            k=k,
            effective_floor=None,
            explanation="Uncertainty floor overflow; finite evidence is required.",
        )

    # Rule 3: if floor exceeds threshold → UNACHIEVABLE
    if effective_floor > threshold:
        return AdjudicatorResult(
            verdict="UNACHIEVABLE",
            threshold=threshold,
            u_ref=u_ref,
            k=k,
            effective_floor=effective_floor,
            explanation=(
                f"Uncertainty floor ({effective_floor:.6g} = {u_ref} × {k}) "
                f"exceeds acceptance threshold ({threshold}). "
                f"This criterion is structurally unachievable regardless of "
                f"model performance. "
                f"Action: relax threshold or reduce u_ref."
            ),
        )

    # Rule 4: floor within threshold → PASS (structurally achievable)
    return AdjudicatorResult(
        verdict="PASS",
        threshold=threshold,
        u_ref=u_ref,
        k=k,
        effective_floor=effective_floor,
        explanation=(
            f"Uncertainty floor ({effective_floor:.6g} = {u_ref} × {k}) "
            f"is within acceptance threshold ({threshold}). "
            f"This criterion is structurally achievable. "
            f"Actual model error must still be measured against threshold."
        ),
    )
