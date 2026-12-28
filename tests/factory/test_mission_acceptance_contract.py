from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from mission_goals import regression_goal

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from services.mission_acceptance import (
    AcceptanceCriteriaError,
    acceptance_criteria_sha256,
    canonicalize_acceptance_criteria,
    criterion_evidence_matches,
    verify_frozen_acceptance_criteria,
)


def test_canonical_ids_and_digest_are_deterministic():
    criteria = [
        {"metric": "relative_error", "target": "<0.03", "tolerance": "0.001"},
        {"criterion_id": "mass-balance", "metric": "mass", "target": 1.0, "tolerance": 1e-8},
    ]
    normalized = canonicalize_acceptance_criteria(criteria)
    assert [item["criterion_id"] for item in normalized] == ["C001", "mass-balance"]
    assert acceptance_criteria_sha256(criteria) == acceptance_criteria_sha256(normalized)


@pytest.mark.parametrize("bad", [
    "not-an-array",
    [None],
    ["   "],
    [{"metric": "", "target": 1, "tolerance": 0}],
    [{"metric": "m", "target": None, "tolerance": 0}],
    [{"metric": "m", "target": 1, "tolerance": ""}],
    [
        {"criterion_id": "same", "metric": "a", "target": 1, "tolerance": 0},
        {"criterion_id": "same", "metric": "b", "target": 2, "tolerance": 0},
    ],
])
def test_rejects_malformed_criteria(bad):
    with pytest.raises(AcceptanceCriteriaError):
        canonicalize_acceptance_criteria(bad)


def test_empty_criteria_are_explicitly_supported_for_legacy_work():
    assert canonicalize_acceptance_criteria(None) == []
    assert acceptance_criteria_sha256([]) == hashlib.sha256(b"[]").hexdigest()


def test_fingerprint_detects_post_freeze_mutation():
    criteria = [{"metric": "error", "target": "<0.01", "tolerance": "0.001"}]
    digest = acceptance_criteria_sha256(criteria)
    assert verify_frozen_acceptance_criteria(criteria, digest)
    changed = [{"metric": "error", "target": "<0.10", "tolerance": "0.001"}]
    assert not verify_frozen_acceptance_criteria(changed, digest)


def test_digest_is_independent_of_object_key_order():
    a = [{"metric": "error", "target": "<0.01", "tolerance": "0.001"}]
    b = [{"tolerance": "0.001", "target": "<0.01", "metric": "error"}]
    assert acceptance_criteria_sha256(a) == acceptance_criteria_sha256(b)


def _request(factory, method, path, ident=2, **kwargs):
    return factory["client"].request(
        method, "/api/v1/tensor/" + path,
        headers=factory["headers"](ident), **kwargs,
    )


def _create(factory, **fields):
    body = {
        "goal": regression_goal(
            "Preserve the declared acceptance contract in HTTP and PostgreSQL.",
            test_declared_criteria_are_frozen_in_http_and_postgres,
        ),
        "repo": "factory-project",
        "runner": "native",
        **fields,
    }
    response = _request(factory, "POST", "missions", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _snapshot(factory, mission_id):
    with factory["engine"].connect() as db:
        return dict(db.execute(text("""
            SELECT acceptance_criteria, acceptance_criteria_sha256,
                   acceptance_criteria_frozen_at, acceptance_criteria_version,
                   acceptance_criteria_freeze_source
            FROM tensor_dev_missions WHERE id = :mid
        """), {"mid": mission_id}).mappings().one())


@pytest.mark.parametrize("fields", [{}, {"acceptance_criteria": None}, {"acceptance_criteria": []}],
                         ids=["omitted", "null", "empty"])
def test_undeclared_criteria_are_null_and_idempotent_without_fabricated_freeze(factory, fields):
    task_key = "acceptance-undeclared-" + uuid4().hex
    created = _create(factory, task_key=task_key, **fields)
    snapshot = _snapshot(factory, created["id"])
    assert snapshot == {
        "acceptance_criteria": None,
        "acceptance_criteria_sha256": None,
        "acceptance_criteria_frozen_at": None,
        "acceptance_criteria_version": 1,
        "acceptance_criteria_freeze_source": "not_declared",
    }
    detail = _request(factory, "GET", f"missions/{created['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["acceptance_criteria_status"] == "not_declared"
    assert detail.json()["acceptance_criteria_integrity"] == "inconclusive"

    retried = _create(factory, task_key=task_key, **fields)
    assert retried["id"] == created["id"]
    assert retried["idempotent"] is True
    assert _snapshot(factory, created["id"]) == snapshot


def test_declared_criteria_are_frozen_in_http_and_postgres(factory):
    criteria = [{"statement": "Return a verifiable result", "requires_test": True}]
    created = _create(factory, acceptance_criteria=criteria)
    expected = canonicalize_acceptance_criteria(criteria)
    snapshot = _snapshot(factory, created["id"])
    assert snapshot["acceptance_criteria"] == expected
    assert snapshot["acceptance_criteria_sha256"] == acceptance_criteria_sha256(expected)
    assert snapshot["acceptance_criteria_frozen_at"] is not None
    assert snapshot["acceptance_criteria_freeze_source"] == "mission_created"
    detail = _request(factory, "GET", f"missions/{created['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["acceptance_criteria"] == expected
    assert detail.json()["acceptance_criteria_status"] == "declared"
    assert detail.json()["acceptance_criteria_integrity"] == "verified"

    # Nullable storage must not provide a way to erase or relabel a frozen contract.
    for assignment in (
        "acceptance_criteria = NULL",
        "acceptance_criteria_sha256 = NULL",
        "acceptance_criteria_frozen_at = NULL",
        "acceptance_criteria_version = acceptance_criteria_version + 1",
        "acceptance_criteria_freeze_source = 'not_declared'",
    ):
        with pytest.raises(DBAPIError, match="frozen and immutable"):
            with factory["engine"].begin() as db:
                db.execute(text(f"UPDATE tensor_dev_missions SET {assignment} WHERE id = :mid"),
                           {"mid": created["id"]})
        assert _snapshot(factory, created["id"]) == snapshot


def test_undeclared_criteria_cannot_be_retroactively_predeclared(factory):
    created = _create(factory)
    criteria = canonicalize_acceptance_criteria([{"statement": "A later declaration"}])
    with pytest.raises(DBAPIError, match="cannot be retroactively marked as predeclared"):
        with factory["engine"].begin() as db:
            db.execute(text("""
                UPDATE tensor_dev_missions
                SET acceptance_criteria = CAST(:criteria AS jsonb),
                    acceptance_criteria_sha256 = :digest,
                    acceptance_criteria_frozen_at = now(),
                    acceptance_criteria_freeze_source = 'mission_created'
                WHERE id = :mid
            """), {"criteria": json.dumps(criteria), "digest": acceptance_criteria_sha256(criteria),
                   "mid": created["id"]})
    assert _snapshot(factory, created["id"])["acceptance_criteria"] is None


def test_start_of_undeclared_task_does_not_claim_predeclared_acceptance(factory):
    created = _create(factory)
    claimed = _request(factory, "POST", "missions/claim", ident=3,
                       json={"agent_id": "undeclared-contract-worker", "runner": "native"})
    assert claimed.status_code == 200, claimed.text
    mission = claimed.json()["mission"]
    assert mission["id"] == created["id"]
    assert mission["acceptance_criteria_status"] == "not_declared"
    started = _request(factory, "POST", f"missions/{created['id']}/start", ident=3,
                       json={"claim_token": mission["claim_token"]})
    assert started.status_code == 200, started.text
    assert started.json()["acceptance_criteria_status"] == "not_declared"
    assert started.json()["acceptance_criteria_freeze_source"] == "legacy_start"
    snapshot = _snapshot(factory, created["id"])
    assert snapshot["acceptance_criteria"] == []
    assert snapshot["acceptance_criteria_freeze_source"] == "legacy_start"


def test_non_finite_criterion_values_are_rejected():
    with pytest.raises(AcceptanceCriteriaError):
        acceptance_criteria_sha256([{
            "metric": "error", "target": float("nan"), "tolerance": 0.01,
        }])


def test_qualitative_criteria_strings_are_canonicalized_for_campaign_tasks():
    criteria = canonicalize_acceptance_criteria([
        "Deliver a reproducible implementation with a regression test."
    ])
    assert criteria == [{
        "statement": "Deliver a reproducible implementation with a regression test.",
        "requires_code": True,
        "requires_test": True,
        "criterion_id": "C001",
    }]
    assert len(acceptance_criteria_sha256(criteria)) == 64


def test_campaign_dispatch_persists_task_criteria_at_creation(factory):
    sessions = {}
    for role in ("strategy", "platform", "data"):
        response = _request(factory, "POST", "factory/agents", ident=1, json={
            "worker_id": "acceptance-" + role, "role": role,
            "model": "gpt-6.1-sol", "user_id": 3,
        })
        assert response.status_code == 200, response.text
        sessions[role] = response.json()["agent_session_id"]
    campaign = _request(factory, "POST", "factory/campaigns", ident=1, json={
        "name": "Acceptance contract persistence",
        "objective": "Preserve each workstream's explicit acceptance criteria before execution.",
        "agent_session_id": sessions["strategy"],
    })
    assert campaign.status_code == 200, campaign.text
    scheduled = _request(factory, "POST", "factory/campaigns/tick/" + sessions["strategy"],
                         ident=3, json={})
    assert scheduled.status_code == 200, scheduled.text
    parent_id = scheduled.json()["mission_id"]
    claimed = _request(factory, "POST", "missions/claim", ident=3, json={
        "agent_id": "acceptance-strategy", "agent_session_id": sessions["strategy"],
        "worker_role": "strategy", "model": "gpt-6.1-sol", "runner": "native",
    })
    assert claimed.status_code == 200, claimed.text
    token = claimed.json()["mission"]["claim_token"]
    started = _request(factory, "POST", f"missions/{parent_id}/start", ident=3,
                       json={"claim_token": token})
    assert started.status_code == 200, started.text
    modes = {"platform": "python-package", "data": "design"}
    dispatched = _request(factory, "POST", f"factory/campaigns/{campaign.json()['id']}/dispatch",
                          ident=3, json={
        "parent_id": parent_id, "claim_token": token, "plan": {"summary": "Contract regression"},
        "tasks": [{"role": role, "execution_mode": mode,
                   "goal": "Deliver the stated workstream with independently verifiable evidence",
                   "acceptance_criteria": ["Deliver the stated artifact and verification evidence"]}
                  for role, mode in modes.items()],
    })
    assert dispatched.status_code == 200, dispatched.text
    children = dispatched.json()["children"]
    assert len(children) == 2
    for child in children:
        code_required = modes[child["worker_role"]] == "python-package"
        expected = [{
            "statement": "Deliver the stated artifact and verification evidence",
            "requires_code": code_required, "requires_test": code_required, "criterion_id": "C001",
        }]
        snapshot = _snapshot(factory, child["id"])
        assert snapshot["acceptance_criteria"] == expected
        assert snapshot["acceptance_criteria_sha256"] == acceptance_criteria_sha256(expected)
        assert snapshot["acceptance_criteria_frozen_at"] is not None
        assert snapshot["acceptance_criteria_freeze_source"] == "mission_created"


@pytest.mark.parametrize("actual,expected,match", [
    ({"passed": True}, {"passed": 1}, False),
    ([1], [True], False),
    ({"nested": [{"n": 1.0}]}, {"nested": [{"n": 1}]}, False),
    ([{"n": False}], [{"n": 0}], False),
    ([1.0], [1], False),
    ({"n": 0}, {"n": False}, False),
    ({"n": 1, "ok": True}, {"ok": True, "n": 1}, True),
    ([{"n": 1.0}, None, False], [{"n": 1.0}, None, False], True),
    ([1, 2], [2, 1], False),
    ({"n": 1}, {"n": 1, "extra": None}, False),
    (True, 1, False),
    (None, None, True),
])
def test_structured_evidence_preserves_exact_leaf_types(actual, expected, match):
    assert criterion_evidence_matches(
        {"evidence_pointer": "/result", "expected": expected},
        {"result": actual},
    ) is match


@pytest.mark.parametrize("pointer,evidence,expected,match", [
    ("/runs/01", {"runs": [0, 3]}, 3, False),
    ("/runs/00", {"runs": [3]}, 3, False),
    ("/runs/١", {"runs": [0, 3]}, 3, False),
    ("/runs/１", {"runs": [0, 3]}, 3, False),
    ("/runs/-", {"runs": [3]}, 3, False),
    ("/a~2b", {"a~2b": 3}, 3, False),
    ("/a~", {"a~": 3}, 3, False),
    ("/" + "x" * 512, {"x" * 512: 3}, 3, False),
    ("/runs/0", {"runs": [3]}, 3, True),
    ("/runs/1", {"runs": [0, 3]}, 3, True),
    ("/runs/01", {"runs": {"01": 3}}, 3, True),
    ("/a~1b/~0", {"a/b": {"~": 3}}, 3, True),
    ("/~01", {"~1": 3}, 3, True),
    ("/", {"": 3}, 3, True),
])
def test_evidence_pointer_exact_resolution(pointer, evidence, expected, match):
    assert criterion_evidence_matches(
        {"evidence_pointer": pointer, "expected": expected}, evidence,
    ) is match


@pytest.mark.parametrize("pointer", ["/a~2b", "/a~", "/a~~0", "/" + "x" * 512])
def test_invalid_pointer_cannot_be_frozen(pointer):
    with pytest.raises(AcceptanceCriteriaError):
        canonicalize_acceptance_criteria([
            {"statement": "Exact evidence", "evidence_pointer": pointer, "expected": 3},
        ])
