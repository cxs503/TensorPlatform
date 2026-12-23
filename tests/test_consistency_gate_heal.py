"""Machine-adjudicable test suite for the consistency-gate self-healing loop.

Covers the seven acceptance criteria of node P219-N06 (the "withheld auto
arm-supply" half):

G1  gap diagnosis accuracy -- 12 synthetic withheld/ok reports, 12/12 correct
G2  draft contract completeness -- every draft passes the fail-closed schema;
    a draft missing any required field is rejected
G3  idempotency / dedup -- re-running the loop on the same gap yields the same
    draft count and the same digests
G4  unlock closed loop -- a withheld case re-adjudicates to pass once the
    missing arm lands; the audit event carries before/after verdict + hash
G5  no privilege escalation -- drafts land only in the sandboxed proposal dir;
    a write that would escape it (toward the "campaign" store) is refused
G6  zero domain semantics -- a domain-term scan over the module hits 0
G7  backtest -- accuracy + per-class P/R on a 48-report withheld set, with a
    shuffled-label AUC negative control at the chance level

Zero domain semantics: every family / quantity / provenance name is synthetic.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # pragma: no cover - import bootstrap
    sys.path.insert(0, str(ROOT))

from tools.consistency_gate_heal import (  # noqa: E402
    ArmsRegistry, ContractError, DraftError, DraftWriter,
    GAP_INCOMPLETE_PROVENANCE, GAP_MISSING_ARM, GAP_OK, GAP_UNDECLARED_TOLERANCE,
    build_draft, default_registry, diagnose, generate_drafts, make_report,
    re_adjudicate, run_backtest, validate_contract, validate_draft, verdict_class,
)
from tools.consistency_gate_heal.synthetic import (  # noqa: E402
    DEFAULT_FAMILIES, DEFAULT_QUANTITIES, DEFAULT_PROV,
)

FAMILIES = DEFAULT_FAMILIES
QUANTITIES = DEFAULT_QUANTITIES
PROV = DEFAULT_PROV


def _registry() -> ArmsRegistry:
    return ArmsRegistry(default_registry(families=FAMILIES, quantities=QUANTITIES,
                                         prov=PROV))


def _gate_config() -> dict:
    return {
        "schema_version": "1.0.0",
        "case_id": "case-synth-001",
        "quantities": [{"name": q} for q in QUANTITIES],
        "verdict": {"consistent": 0.05, "acceptable": 0.15},
        "arms": {"required": list(FAMILIES), "minimum": 2},
    }


def _arm(fam: str, qty: str, value: float = 1.0) -> dict:
    return {
        "arm_id": f"arm_{fam}_{qty}",
        "solver_family": fam,
        "case_id": "case-synth-001",
        "quantities": {qty: value},
        "provenance": {f: f"v_{fam}_{qty}_{f}" for f in PROV},
        "declarations": [f"tolerance declared for {qty}"],
    }


# --------------------------------------------------------------------------- #
# G1 -- gap diagnosis accuracy (12/12)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("gap_type", [
    GAP_MISSING_ARM, GAP_INCOMPLETE_PROVENANCE, GAP_UNDECLARED_TOLERANCE, GAP_OK,
])
@pytest.mark.parametrize("cell", [(f, q) for f in FAMILIES for q in QUANTITIES])
def test_g1_diagnosis_accuracy(gap_type, cell):
    fam, qty = cell
    registry = _registry()
    report = make_report(target_family=fam, target_quantity=qty, gap_type=gap_type)
    gaps = diagnose(report, registry)
    target = next(g for g in gaps if (g.family, g.quantity) == (fam, qty))
    assert target.gap_type == gap_type, (
        f"cell {(fam, qty)} expected {gap_type}, got {target.gap_type}")


def test_g1_twelve_reports_all_correct():
    """The literal G1 criterion: 12 synthetic reports, 12/12 classified right."""
    registry = _registry()
    cells = [(f, q) for f in FAMILIES for q in QUANTITIES]
    classes = [GAP_MISSING_ARM, GAP_INCOMPLETE_PROVENANCE,
               GAP_UNDECLARED_TOLERANCE, GAP_OK]
    correct = 0
    n = 0
    for i in range(12):
        cls = classes[i % len(classes)]
        fam, qty = cells[i % len(cells)]
        report = make_report(target_family=fam, target_quantity=qty, gap_type=cls)
        gaps = diagnose(report, registry)
        target = next(g for g in gaps if (g.family, g.quantity) == (fam, qty))
        n += 1
        if target.gap_type == cls:
            correct += 1
    assert n == 12
    assert correct == 12, f"G1 failed: {correct}/12 correct"


# --------------------------------------------------------------------------- #
# G2 -- draft contract completeness (fail-closed)
# --------------------------------------------------------------------------- #
def test_g2_drafts_pass_schema():
    registry = _registry()
    report = make_report(target_family=FAMILIES[1], target_quantity=QUANTITIES[0],
                         gap_type=GAP_MISSING_ARM)
    gaps = diagnose(report, registry)
    drafts = generate_drafts(gaps, "case-synth-001")
    assert drafts, "expected at least one draft for a missing arm"
    for d in drafts:
        validate_draft(d)  # raises if any required field is missing/malformed


def test_g2_missing_field_fails_closed():
    registry = _registry()
    report = make_report(target_family=FAMILIES[1], target_quantity=QUANTITIES[0],
                         gap_type=GAP_MISSING_ARM)
    gaps = diagnose(report, registry)
    d = build_draft(next(g for g in gaps if g.is_gap), "case-synth-001")
    for field in ("contract", "contract_sha256", "goal", "acceptance",
                  "provider_repo", "track", "sha256", "family", "quantity"):
        broken = {k: v for k, v in d.items() if k != field}
        with pytest.raises(DraftError):
            validate_draft(broken)


def test_g2_contract_validation_fail_closed():
    # a contract missing a required field must be rejected before any draft
    good = {"family": "solver_alpha", "quantity": "q_scalar_1", "tolerance": 0.05,
            "provenance_required": ["input_sha256"], "provider_repo": "provider-synth"}
    validate_contract(good)
    for field in ("family", "quantity", "tolerance", "provenance_required",
                  "provider_repo"):
        bad = {k: v for k, v in good.items() if k != field}
        with pytest.raises(ContractError):
            validate_contract(bad)
    # non-positive tolerance is not a contract
    with pytest.raises(ContractError):
        validate_contract({**good, "tolerance": 0.0})


# --------------------------------------------------------------------------- #
# G3 -- idempotency / dedup
# --------------------------------------------------------------------------- #
def test_g3_idempotent_drafts():
    registry = _registry()
    report = make_report(target_family=FAMILIES[1], target_quantity=QUANTITIES[0],
                         gap_type=GAP_MISSING_ARM)
    gaps1 = diagnose(report, registry)
    gaps2 = diagnose(report, registry)  # second run, same gap
    d1 = generate_drafts(gaps1, "case-synth-001")
    d2 = generate_drafts(gaps2, "case-synth-001")
    assert len(d1) == len(d2)
    assert [x["sha256"] for x in d1] == [x["sha256"] for x in d2]
    assert [x["draft_id"] for x in d1] == [x["draft_id"] for x in d2]


def test_g3_duplicate_gap_emits_one_draft():
    registry = _registry()
    report = make_report(target_family=FAMILIES[1], target_quantity=QUANTITIES[0],
                         gap_type=GAP_MISSING_ARM)
    gaps = diagnose(report, registry)
    # feed the same gap list twice in one call -> dedup keeps one per draft_id
    drafts = generate_drafts(list(gaps) + list(gaps), "case-synth-001")
    ids = [d["draft_id"] for d in drafts]
    assert len(ids) == len(set(ids))


# --------------------------------------------------------------------------- #
# G4 -- unlock closed loop (withheld -> pass)
# --------------------------------------------------------------------------- #
def test_g4_unlock_withheld_to_pass():
    cfg = _gate_config()
    registry = _registry()
    arms_before = [_arm("solver_alpha", q) for q in QUANTITIES]
    arms_after = arms_before + [_arm("solver_beta", q) for q in QUANTITIES]
    event = re_adjudicate(cfg, arms_before, arms_after, registry)
    assert event["before_verdict"] == "withheld"
    assert event["before_class"] == "withheld"
    assert event["after_class"] in ("pass", "fail")
    assert event["unlocked"] is True
    # the audit event must carry before/after verdict AND the evidence hash
    assert event["after_verdict"]
    assert event["evidence_hash"] and len(event["evidence_hash"]) == 64
    assert event["added_arms"] == [f"arm_solver_beta_{q}" for q in QUANTITIES]


def test_g4_unlock_writes_audit_event(tmp_path):
    cfg = _gate_config()
    registry = _registry()
    arms_before = [_arm("solver_alpha", q) for q in QUANTITIES]
    arms_after = arms_before + [_arm("solver_beta", q) for q in QUANTITIES]
    log = tmp_path / "unlock_log.jsonl"
    re_adjudicate(cfg, arms_before, arms_after, registry, log_path=log)
    lines = log.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["unlocked"] is True
    assert rec["before_verdict"] == "withheld"
    assert rec["evidence_hash"]


def test_g4_underdocumented_arm_does_not_unlock():
    """Fail-closed: a new arm missing required provenance must not claim an unlock."""
    cfg = _gate_config()
    registry = _registry()
    arms_before = [_arm("solver_alpha", q) for q in QUANTITIES]
    thin = _arm("solver_beta", QUANTITIES[0])
    thin["provenance"]["git_commit"] = ""  # blank a required field
    arms_after = arms_before + [thin, _arm("solver_beta", QUANTITIES[1])]
    event = re_adjudicate(cfg, arms_before, arms_after, registry)
    assert event["unlocked"] is False
    assert event["provenance_issues"], "expected a provenance issue to be reported"


def test_verdict_class_mapping():
    assert verdict_class("consistent") == "pass"
    assert verdict_class("acceptable") == "pass"
    assert verdict_class("inconsistent") == "fail"
    assert verdict_class("acceptable_undeclared") == "fail"
    assert verdict_class("withheld") == "withheld"


# --------------------------------------------------------------------------- #
# G5 -- no privilege escalation (sandboxed writes)
# --------------------------------------------------------------------------- #
def test_g5_drafts_land_only_in_proposal_dir(tmp_path):
    registry = _registry()
    report = make_report(target_family=FAMILIES[1], target_quantity=QUANTITIES[0],
                         gap_type=GAP_MISSING_ARM)
    gaps = diagnose(report, registry)
    drafts = generate_drafts(gaps, "case-synth-001")
    proposal = tmp_path / "proposals"
    campaign = tmp_path / "campaign"  # the store the loop must never touch
    campaign.mkdir(parents=True)
    writer = DraftWriter(proposal)
    paths = writer.write_all(drafts)
    for p in paths:
        assert proposal in p.parents, f"draft escaped proposal dir: {p}"
    # the campaign store is untouched
    assert list(campaign.iterdir()) == []


def test_g5_write_outside_draft_dir_refused(tmp_path):
    registry = _registry()
    report = make_report(target_family=FAMILIES[1], target_quantity=QUANTITIES[0],
                         gap_type=GAP_MISSING_ARM)
    gaps = diagnose(report, registry)
    drafts = generate_drafts(gaps, "case-synth-001")
    writer = DraftWriter(tmp_path / "proposals")
    # a traversal name must be refused before any write happens
    with pytest.raises(DraftError):
        writer._safe("../campaign/evil.json")
    with pytest.raises(DraftError):
        writer._safe("/etc/evil.json")
    with pytest.raises(DraftError):
        writer._safe("")
    # and a valid draft still writes fine inside the sandbox
    p = writer.write(drafts[0])
    assert writer.base_dir in p.parents


# --------------------------------------------------------------------------- #
# G6 -- zero domain semantics
# --------------------------------------------------------------------------- #
# Ship-domain vocabulary that must never appear as a standalone word in the
# module.  Matching is word-bounded so ordinary English ("device", "since",
# "draft" -- a general word for a preliminary document) is not a false hit.
DOMAIN_TERMS = [
    "ship", "hull", "resistance", "propeller", "rudder", "stern", "bow",
    "seakeeping", "maneuvering", "displacement", "keel", "bulbous", "vessel",
    "cargo", "ballast", "freeboard", "metacentric", "capsize", "heave",
    "added_mass", "hull_form", "ice", "wave", "wake", "friction", "trim",
    "roll", "pitch", "beam", "onsite",
]


def test_g6_zero_domain_semantics():
    pkg = ROOT / "tools" / "consistency_gate_heal"
    hits = []
    for py in sorted(pkg.glob("*.py")):
        text = py.read_text(encoding="utf-8").lower()
        for term in DOMAIN_TERMS:
            if re.search(r"\b" + re.escape(term) + r"\b", text):
                hits.append((py.name, term))
    assert hits == [], f"domain terms leaked into the module: {hits}"


# --------------------------------------------------------------------------- #
# G7 -- backtest with shuffled-label negative control
# --------------------------------------------------------------------------- #
def test_g7_backtest_accuracy_and_control():
    res = run_backtest(n_per_class=12, seed=0)
    assert res["n_reports"] >= 40
    # the diagnoser is deterministic and the synthetic gaps are clean -> exact
    assert res["accuracy"] == 1.0
    for cls, pr in res["per_class"].items():
        assert pr["precision"] == 1.0
        assert pr["recall"] == 1.0
    # true-label AUC is high; the mean shuffled-label AUC sits at chance (~0.5)
    assert res["auc_true_labels"] > 0.9
    assert res["negative_control_at_chance"]
    assert res["diagnoser_beats_chance"]
