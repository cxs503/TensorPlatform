"""Tests for the evidence-density task scheduler (m28559).

The mechanism is a self-optimising scheduling dimension: each task carries an
evidence profile (count/quality/coverage/need), from which an evidence density
[0,1] is derived; the scheduler allocates a dynamic weight
(base * (1-density)^gamma) so under-evidenced tasks are pulled forward and
over-evidenced tasks pushed back.  As evidence accumulates the weights shift —
the queue re-orders itself without human intervention.

Fixture vocabulary is deliberately synthetic (``dom-alpha``, ``w-beta-2``) so the
suite proves the mechanism is domain-free: nothing here depends on — or
hard-codes — any tenant domain's words.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from services import evidence_density_scheduler as eds

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND = REPO_ROOT / "backend"


# ─────────────────────────────── fixtures ─────────────────────────────────

def _task(task_id="dom-alpha/t-001", *, count=0, quality=None, coverage=0.0, need=1):
    return {"task_id": task_id, "evidence": {
        "count": count,
        "quality": quality,
        "coverage": coverage,
        "need": need,
    }}


# ─────────────────────────────── density ──────────────────────────────────

def test_zero_evidence_task_has_density_zero():
    assert eds.evidence_density(_task()["evidence"]) == 0.0


def test_fully_evidenced_task_has_density_one():
    profile = {"count": 5, "quality": "REAL", "coverage": 1.0, "need": 5}
    assert eds.evidence_density(profile) == 1.0


def test_density_is_monotone_in_each_component():
    base = {"count": 1, "quality": 0.5, "coverage": 0.5, "need": 4}
    more_count = dict(base, count=2)
    better_quality = dict(base, quality=0.8)
    more_coverage = dict(base, coverage=0.9)
    d0 = eds.evidence_density(base)
    assert eds.evidence_density(more_count) > d0
    assert eds.evidence_density(better_quality) > d0
    assert eds.evidence_density(more_coverage) > d0


def test_volume_is_capped_at_need():
    # count >= need → volume = 1; extra evidence cannot push density past 1
    profile = {"count": 100, "quality": "REAL", "coverage": 1.0, "need": 5}
    assert eds.evidence_density(profile) == 1.0


def test_quality_labels_map_to_weights():
    assert eds.evidence_density({"count": 1, "quality": "REAL", "coverage": 1.0, "need": 1}) == 1.0
    assert eds.evidence_density({"count": 1, "quality": "MOCK", "coverage": 1.0, "need": 1}) < 1.0
    assert eds.evidence_density({"count": 1, "quality": "STUB", "coverage": 1.0, "need": 1}) < \
        eds.evidence_density({"count": 1, "quality": "MOCK", "coverage": 1.0, "need": 1})
    # case-insensitive
    assert eds.evidence_density({"count": 1, "quality": "real", "coverage": 1.0, "need": 1}) == 1.0


def test_need_must_be_positive():
    with pytest.raises(eds.DensityError, match="need must be >= 1"):
        eds.evidence_density({"count": 1, "need": 0})


# ─────────────────────────────── weight ───────────────────────────────────

def test_weight_is_monotone_decreasing_in_density():
    assert eds.dynamic_weight(0.0) == pytest.approx(eds.DEFAULT_CONFIG["base_weight"])
    assert eds.dynamic_weight(1.0) == 0.0
    assert eds.dynamic_weight(0.3) > eds.dynamic_weight(0.7)


def test_gamma_shapes_the_curve():
    # gamma=2 is more aggressive: a 0.5-density task gets 0.25 weight (vs 0.5 linear)
    assert eds.dynamic_weight(0.5, config={"gamma": 2.0}) == pytest.approx(0.25)
    assert eds.dynamic_weight(0.5, config={"gamma": 1.0}) == pytest.approx(0.5)


def test_base_weight_scales_the_curve():
    assert eds.dynamic_weight(0.5, config={"base_weight": 2.0}) == pytest.approx(1.0)


# ─────────────────────────────── config ───────────────────────────────────

def test_default_config_is_a_valid_distribution():
    cfg = eds.validate_config(None)
    assert cfg == eds.DEFAULT_CONFIG
    assert abs(cfg["volume_weight"] + cfg["quality_weight"] + cfg["coverage_weight"] - 1.0) <= eds.W_TOL


@pytest.mark.parametrize("bad,fragment", [
    ({"base_weight": 0}, "base_weight must be > 0"),
    ({"base_weight": -1}, "base_weight must be > 0"),
    ({"gamma": 0}, "gamma must be > 0"),
    ({"volume_weight": 0.5, "quality_weight": 0.5}, "sum to 1.0"),   # 1.0 + 0.3 default
    ({"volume_weight": -0.1}, "non-negative"),
    ({"volume_weight": "0.4"}, "must be a number"),
])
def test_config_validation_rejects_invalid_distributions(bad, fragment):
    with pytest.raises(eds.ConfigError, match=fragment):
        eds.validate_config(bad)


def test_config_signature_is_deterministic_and_versioned():
    assert eds.config_signature(eds.DEFAULT_CONFIG) == eds.config_signature(eds.DEFAULT_CONFIG)
    assert len(eds.config_signature(eds.DEFAULT_CONFIG)) == 16
    assert eds.config_signature({"gamma": 2.0}) != eds.config_signature(eds.DEFAULT_CONFIG)


# ─────────────────────────────── allocation ────────────────────────────

def test_under_evidenced_task_is_ranked_ahead_of_over_evidenced():
    pool = [
        _task("dom-alpha/t-001", count=0),                       # no evidence
        _task("dom-alpha/t-002", count=5, quality="REAL", coverage=1.0, need=5),  # fully evidenced
    ]
    result = eds.allocate_weights(pool)
    order = [r["task_id"] for r in result["schedule"]]
    assert order[0] == "dom-alpha/t-001"          # under-evidenced → highest priority
    assert order[1] == "dom-alpha/t-002"
    assert result["schedule"][0]["density"] == 0.0
    assert result["schedule"][1]["density"] == 1.0
    assert result["schedule"][0]["weight"] > result["schedule"][1]["weight"]
    # shares sum to 1
    assert abs(sum(r["share"] for r in result["schedule"]) - 1.0) <= 1e-6


def test_schedule_is_deterministic():
    pool = [_task(f"dom-alpha/t-{i:03d}", count=i % 3) for i in range(6)]
    r1 = eds.allocate_weights(pool)
    r2 = eds.allocate_weights(pool)
    assert [x["task_id"] for x in r1["schedule"]] == [x["task_id"] for x in r2["schedule"]]
    assert r1["signature"] == r2["signature"]


def test_self_optimisation_loop_reshuffles_as_evidence_accumulates():
    """The core self-optimisation property: as a task's evidence grows its
    weight drops and an under-evidenced peer moves up."""
    pool = [
        _task("dom-alpha/t-001", count=1, quality="MOCK", coverage=0.3, need=5),
        _task("dom-alpha/t-002", count=0, need=5),
    ]
    before = eds.schedule_order(pool)
    assert before[0] == "dom-alpha/t-002"          # the empty task leads

    # t-001 accumulates evidence (reports + provenance + coverage)
    grown = [
        _task("dom-alpha/t-001", count=5, quality="REAL", coverage=1.0, need=5),
        _task("dom-alpha/t-002", count=0, need=5),
    ]
    after = eds.schedule_order(grown)
    assert after[0] == "dom-alpha/t-002"           # still leads (it is the gap)
    # the gap between the two tasks widened: t-001's weight fell
    w_grown = {r["task_id"]: r["weight"] for r in eds.allocate_weights(grown)["schedule"]}
    w_before = {r["task_id"]: r["weight"] for r in eds.allocate_weights(pool)["schedule"]}
    assert w_grown["dom-alpha/t-001"] < w_before["dom-alpha/t-001"]


def test_all_fully_evidenced_pool_has_zero_weights_and_stable_order():
    pool = [
        _task("dom-alpha/t-001", count=5, quality="REAL", coverage=1.0, need=5),
        _task("dom-alpha/t-002", count=5, quality="REAL", coverage=1.0, need=5),
    ]
    result = eds.allocate_weights(pool)
    assert all(r["weight"] == 0.0 for r in result["schedule"])
    assert all(r["share"] == 0.0 for r in result["schedule"])
    # deterministic tie-break on task_id
    assert [r["task_id"] for r in result["schedule"]] == ["dom-alpha/t-001", "dom-alpha/t-002"]


def test_empty_pool_is_rejected():
    with pytest.raises(eds.DensityError, match="task pool is empty"):
        eds.allocate_weights([])


def test_task_requires_non_empty_id():
    with pytest.raises(eds.DensityError, match="non-empty task_id"):
        eds.allocate_weights([{"task_id": "", "evidence": {}}])


# ─────────────────── domain-free + migration contract ───────────────────

DOMAIN_WORDS = ["阻力", "推进", "耐波", "操纵", "稳性", "结构", "振动", "噪声", "冰区", "绿色"]
DOMAIN_WORDS_EN = ["resistance", "propulsion", "seakeeping", "maneuvering", "hydrostatics",
                   "vibration", "noise", "hull", "propeller", "slamming"]


def test_mechanism_source_carries_no_domain_vocabulary():
    sources = [
        BACKEND / "services" / "evidence_density_scheduler.py",
        BACKEND / "api" / "evidence_density_scheduler.py",
        BACKEND / "migrations" / "104_evidence_density_scheduler.sql",
    ]
    for path in sources:
        assert path.exists(), f"missing artefact: {path}"
        blob = path.read_text(encoding="utf-8")
        hits = [w for w in DOMAIN_WORDS if w in blob]
        hits += [w for w in DOMAIN_WORDS_EN if re.search(rf"\b{w}", blob, re.IGNORECASE)]
        assert not hits, f"{path.name} hard-codes domain vocabulary: {hits}"


def test_migration_declares_the_mechanism_contract():
    sql = (BACKEND / "migrations" / "104_evidence_density_scheduler.sql").read_text(encoding="utf-8")
    required = [
        "evidence_density_config", "evidence_density_schedule_log",
        "evidence_density", "evidence_weight", "evidence_density_config_version",
        "ck_evidence_density_config_sum",
    ]
    missing = [token for token in required if token not in sql]
    assert not missing, f"migration missing: {missing}"
    # idempotency + append-only discipline
    assert "CREATE TABLE IF NOT EXISTS" in sql
    assert "DROP TABLE" not in sql.upper()
    assert "BEGIN;" in sql and "COMMIT;" in sql


# ────────────────────── API surface + wiring gate ───────────────────────

def test_api_router_exposes_the_mechanism_endpoints():
    from api import evidence_density_scheduler as api  # noqa: PLC0415  (import locally: needs app env)

    routes = {(r.path, m) for r in api.router.routes for m in getattr(r, "methods", ())}
    expected = {
        ("/tensor/evidence-density/config", "GET"),
        ("/tensor/evidence-density/config", "PUT"),
        ("/tensor/evidence-density/schedule", "POST"),
        ("/tensor/evidence-density/pool-schedule", "POST"),
        ("/tensor/evidence-density/self-declaration", "GET"),
    }
    assert expected <= routes, f"missing endpoints: {sorted(expected - routes)}"
    assert api.router.prefix == "/tensor/evidence-density"


def test_wiring_is_feature_flagged_so_the_live_dispatch_path_is_untouched():
    main_src = (BACKEND / "main.py").read_text(encoding="utf-8")
    assert 'os.getenv("TP_EVIDENCE_DENSITY_SCHEDULER", "0") == "1"' in main_src
    gate = main_src.index('os.getenv("TP_EVIDENCE_DENSITY_SCHEDULER"')
    mount = main_src.index("_evidence_density_scheduler.router")
    assert gate < mount, "router must be mounted only behind the flag"


def test_router_mounts_under_the_api_prefix_when_the_flag_is_on():
    """The integration line in main.py is `include_router(router, prefix="/api/v1")`."""
    from fastapi import FastAPI  # noqa: PLC0415

    from api import evidence_density_scheduler as api  # noqa: PLC0415

    app = FastAPI()
    app.include_router(api.router, prefix="/api/v1")
    paths = set(app.openapi()["paths"])
    assert "/api/v1/tensor/evidence-density/config" in paths
    assert "/api/v1/tensor/evidence-density/schedule" in paths


# ──────────────────────────── self / Q1 ────────────────────────────────

def test_self_declaration_is_s3_and_carries_no_exploration_budget():
    decl = eds.self_declare("evidence-density-scheduler")
    assert decl["declared_tier"] == "S3"
    assert decl["declared_label"] == "建设"
    assert "exploration budget" in decl["rationale"]
    assert decl["signature"] == eds.config_signature(eds.DEFAULT_CONFIG)
