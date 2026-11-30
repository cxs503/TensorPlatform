"""Evidence-density task scheduler — dynamic weight allocation from evidence density.

Purpose
-------
The platform's mission queue is a flat FIFO (a claim picks ``ORDER BY id``).
This mechanism adds a *self-optimising* scheduling dimension: each task carries
an **evidence profile** (how much evidence has accumulated for it), from which
an **evidence density** score is derived; the scheduler then allocates a
**dynamic weight** to each task — under-evidenced tasks (low density) are pulled
forward (higher weight), over-evidenced tasks (high density) are pushed back
(lower weight).  As evidence accumulates the weights shift, so the queue
re-orders itself without any human intervention.

Three governance rules ride on the mechanism:

1. **Evidence density is a normalised [0,1] score.**  It is a convex combination
   of three components — *volume* (evidence count vs the task's evidence need),
   *quality* (REAL=1.0 / MOCK=0.3 / STUB=0.1), and *coverage* (fraction of
   evidence dimensions present).  Component weights are configurable and must
   sum to 1 (±``W_TOL``).

2. **Dynamic weight is a monotone decreasing function of density.**
   ``weight = base * (1 - density)^gamma`` — a task with no evidence gets the
   full base weight, a fully-evidenced task gets zero.  ``gamma`` shapes the
   curve (``gamma=1`` linear, ``gamma>1`` aggressive deprioritisation of dense
   tasks).

3. **The schedule is deterministic and recomputable.**  Given the same pool and
   config, the same order comes out; given a pool whose evidence has grown, the
   order shifts.  This is the self-optimisation loop: no human, no side effects.

Design constraints honoured here
-------------------------------
* Zero domain semantics: this module knows about evidence counts, quality
  weights, coverage and weights only.  No physics/vessel vocabulary is
  hard-coded (a machine check in
  ``backend/tests/test_evidence_density_scheduler.py`` enforces this).
* No I/O, no DB, no network: every function is pure and deterministic, so the
  dispatcher, the API layer and the acceptance harness can all share it.
* Append-only honesty: the schedule log (migration 104) is append-only; a
  computed schedule cannot be overwritten.

Environment flag (integration point)
------------------------------------
``TP_EVIDENCE_DENSITY_SCHEDULER=1`` enables the API surface
(``backend/api/evidence_density_scheduler.py``).  Default is *off*: the
mechanism lands as a self-contained, additive capability and the live dispatch
path is untouched until the platform freeze is lifted.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping, Sequence

__all__ = [
    "QUALITY_WEIGHTS",
    "DEFAULT_CONFIG",
    "W_TOL",
    "DensityError",
    "ConfigError",
    "validate_config",
    "config_signature",
    "evidence_density",
    "dynamic_weight",
    "allocate_weights",
    "schedule_order",
    "self_declare",
]

# ─────────────────────────────── constants ───────────────────────────────

#: evidence quality labels → weight (REAL is a real algorithm, MOCK is
#: hard-coded/random, STUB is an empty shell — the platform's evidence grading)
QUALITY_WEIGHTS: dict[str, float] = {"REAL": 1.0, "MOCK": 0.3, "STUB": 0.1}

#: starting weight config — adjustable through :func:`validate_config`
DEFAULT_CONFIG: dict[str, float] = {
    "base_weight": 1.0,
    "gamma": 1.0,
    "volume_weight": 0.4,
    "quality_weight": 0.3,
    "coverage_weight": 0.3,
}

#: tolerance for "component weights sum to one"
W_TOL = 1e-6

_CONFIG_KEYS: tuple[str, ...] = (
    "base_weight", "gamma", "volume_weight", "quality_weight", "coverage_weight",
)


class DensityError(ValueError):
    """Raised for malformed evidence profile / task pool input."""


class ConfigError(DensityError):
    """Raised when a weight config is not a valid distribution."""


# ──────────────────────────────── config ─────────────────────────────────


def validate_config(config: Any) -> dict[str, float]:
    """Validate a weight config; returns a normalised copy.

    ``base_weight`` must be > 0, ``gamma`` > 0, and the three component weights
    (volume/quality/coverage) must be non-negative and sum to 1 (±``W_TOL``).
    ``None`` returns the built-in default.
    """
    if config is None:
        return dict(DEFAULT_CONFIG)
    if not isinstance(config, Mapping):
        raise ConfigError("config must be a mapping")
    cfg = dict(DEFAULT_CONFIG)
    for key in _CONFIG_KEYS:
        if key in config:
            value = config[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ConfigError(f"{key} must be a number")
            cfg[key] = float(value)
    if cfg["base_weight"] <= 0:
        raise ConfigError("base_weight must be > 0")
    if cfg["gamma"] <= 0:
        raise ConfigError("gamma must be > 0")
    for key in ("volume_weight", "quality_weight", "coverage_weight"):
        if cfg[key] < 0:
            raise ConfigError(f"{key} must be non-negative")
    wsum = cfg["volume_weight"] + cfg["quality_weight"] + cfg["coverage_weight"]
    if abs(wsum - 1.0) > W_TOL:
        raise ConfigError(f"component weights must sum to 1.0 (got {wsum})")
    return cfg


def config_signature(config: Any) -> str:
    """Deterministic 16-char signature of a weight config (for versioning)."""
    cfg = validate_config(config)
    blob = json.dumps(cfg, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


# ──────────────────────────── evidence density ───────────────────────────


def _quality(value: Any) -> float:
    """Normalise an evidence-quality value to [0,1].

    Accepts a quality label (``REAL``/``MOCK``/``STUB``, case-insensitive) or a
    bare number.
    """
    if value is None:
        return 0.0
    if isinstance(value, str):
        key = value.strip().upper()
        if key in QUALITY_WEIGHTS:
            return QUALITY_WEIGHTS[key]
        raise DensityError(f"unknown evidence quality: {value!r}")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DensityError("quality must be a number or a quality label")
    return min(1.0, max(0.0, float(value)))


def _num(value: Any, default: float, name: str) -> float:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DensityError(f"{name} must be a number")
    return float(value)


def evidence_density(profile: Mapping[str, Any], *, config: Any = None) -> float:
    """Compute the evidence density of a task in [0,1].

    ``profile`` = ``{"count": int, "quality": float|label, "coverage": float,
    "need": int}``.  ``need`` (evidence records required) defaults to 1 and must
    be >= 1.  Density is the convex combination of

        volume   = min(count / need, 1)
        quality  = quality weight in [0,1]
        coverage = coverage fraction in [0,1]

    using the config's component weights.  A task with no evidence at all has
    density 0; a task that meets its need at full quality/coverage has density 1.
    """
    cfg = validate_config(config)
    count = max(0.0, _num(profile.get("count"), 0.0, "count"))
    need = _num(profile.get("need"), 1.0, "need")
    if need < 1:
        raise DensityError("need must be >= 1")
    quality = _quality(profile.get("quality"))
    coverage = min(1.0, max(0.0, _num(profile.get("coverage"), 0.0, "coverage")))
    volume = min(count / need, 1.0)
    wsum = cfg["volume_weight"] + cfg["quality_weight"] + cfg["coverage_weight"]
    density = (
        cfg["volume_weight"] * volume
        + cfg["quality_weight"] * quality
        + cfg["coverage_weight"] * coverage
    ) / wsum
    return round(min(1.0, max(0.0, density)), 6)


def dynamic_weight(density: float, *, config: Any = None) -> float:
    """Map an evidence density to a scheduling weight.

    ``weight = base * (1 - density)^gamma`` — monotone decreasing in density:
    density 0 → full base weight (max priority), density 1 → 0 (deprioritised).
    """
    cfg = validate_config(config)
    d = min(1.0, max(0.0, float(density)))
    return round(cfg["base_weight"] * (1.0 - d) ** cfg["gamma"], 6)


# ─────────────────────────────── allocation ──────────────────────────────


def allocate_weights(
    tasks: Sequence[Mapping[str, Any]], *, config: Any = None
) -> dict[str, Any]:
    """Allocate dynamic weights across a task pool and rank it.

    ``tasks`` = ``[{"task_id": ..., "evidence": {profile}}, ...]``.  Returns

        {"schedule": [{"task_id", "density", "weight", "share", "rank"}...],
         "config": ..., "signature": ...}

    ``share`` is the weight normalised to the pool (sums to 1 when any weight is
    positive); ``rank`` 1 = highest priority.  Ties break on ``task_id`` so the
    order is deterministic.
    """
    cfg = validate_config(config)
    if not tasks:
        raise DensityError("task pool is empty")
    rows: list[dict[str, Any]] = []
    for task in tasks:
        tid = str(task.get("task_id") or "").strip()
        if not tid:
            raise DensityError("task requires a non-empty task_id")
        profile = task.get("evidence") or {}
        density = evidence_density(profile, config=cfg)
        weight = dynamic_weight(density, config=cfg)
        rows.append({"task_id": tid, "density": density, "weight": weight})
    total = sum(r["weight"] for r in rows)
    if total > 0:
        for r in rows:
            r["share"] = round(r["weight"] / total, 6)
    else:
        # every task fully evidenced → all weights zero; shares stay 0
        for r in rows:
            r["share"] = 0.0
    rows.sort(key=lambda r: (-r["weight"], r["task_id"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return {
        "schedule": rows,
        "config": cfg,
        "signature": config_signature(cfg),
        "pool_size": len(rows),
    }


def schedule_order(
    tasks: Sequence[Mapping[str, Any]], *, config: Any = None
) -> list[str]:
    """Priority-ordered task ids for a pool (1 = highest priority)."""
    return [r["task_id"] for r in allocate_weights(tasks, config=config)["schedule"]]


# ────────────────────────────── self / Q1 ───────────────────────────────


def self_declare(mission_id: str | int) -> dict[str, Any]:
    """The mechanism declares itself S3 (建设): new platform capability.

    The gate that evaluates the mechanism is the same gate the mechanism ships,
    so the declaration is emitted by the shared code path rather than hand-written.
    """
    return {
        "mission_id": mission_id,
        "declared_tier": "S3",
        "declared_label": "建设",
        "rationale": ("Evidence-density dynamic weight allocation is new platform "
                      "capability (建设), not a breakthrough experiment; it carries "
                      "no exploration budget."),
        "mechanism": "evidence_density_scheduler",
        "config": dict(DEFAULT_CONFIG),
        "signature": config_signature(DEFAULT_CONFIG),
    }
