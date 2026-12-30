"""End-to-end API contract tests for immutable mission acceptance criteria."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from mission_goals import regression_goal

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


def test_criteria_survive_create_claim_start_complete_and_cannot_be_mutated(factory, monkeypatch):
    from api import tensor_missions

    monkeypatch.setattr(tensor_missions, "get_factory_profile", lambda: None)
    monkeypatch.setattr(tensor_missions, "validate_projects", lambda repo, co_repos=None: None)
    monkeypatch.setattr(tensor_missions, "validate_base_ref", lambda base_ref: None)
    monkeypatch.setattr(tensor_missions, "_repo_resolvable", lambda repo: True)

    criteria = [{
        "criterion_id": "relative-error",
        "metric": "relative_error",
        "target": "<0.03",
        "tolerance": "0.001",
    }]
    client = factory["client"]
    created = client.post(
        "/api/v1/tensor/missions",
        headers=factory["headers"](2),
        json={
            "goal": regression_goal(
                "Keep numerical acceptance criteria immutable from submission through completion.",
                test_criteria_survive_create_claim_start_complete_and_cannot_be_mutated,
            ),
            "repo": "TensorPlatform",
            "acceptance_criteria": criteria,
        },
    )
    assert created.status_code == 200, created.text
    mission_id = created.json()["id"]

    detail = client.get(f"/api/v1/tensor/missions/{mission_id}", headers=factory["headers"](1))
    assert detail.status_code == 200, detail.text
    assert detail.json()["acceptance_criteria"] == criteria
    digest = detail.json()["acceptance_criteria_sha256"]
    assert len(digest) == 64
    assert detail.json()["acceptance_criteria_freeze_source"] == "mission_created"

    claimed = client.post(
        "/api/v1/tensor/missions/claim",
        headers=factory["headers"](3),
        json={"agent_id": "acceptance-contract-test", "runner": "openhands"},
    )
    assert claimed.status_code == 200, claimed.text
    assert claimed.json()["claimed"] is True
    mission = claimed.json()["mission"]
    assert mission["id"] == mission_id
    assert mission["acceptance_criteria"] == criteria
    assert mission["acceptance_criteria_sha256"] == digest

    started = client.post(
        f"/api/v1/tensor/missions/{mission_id}/start",
        headers=factory["headers"](3),
        json={"claim_token": mission["claim_token"]},
    )
    assert started.status_code == 200, started.text
    assert started.json()["acceptance_criteria_sha256"] == digest
    assert started.json()["acceptance_criteria_status"] == "declared"

    completed = client.post(
        f"/api/v1/tensor/missions/{mission_id}/complete",
        headers=factory["headers"](3),
        json={
            "claim_token": mission["claim_token"],
            "status": "succeeded",
            "acceptance": True,
            "branch": "feat/acceptance-contract-test",
            "head_commit": "a" * 40,
            "base_commit": "B" * 40,
            "summary": {
                "headline": "Contract persistence integration test",
                "quality_gate": {"passed": True, "artifacts": []},
            },
        },
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "awaiting_acceptance"

    after = client.get(f"/api/v1/tensor/missions/{mission_id}", headers=factory["headers"](1))
    evidence = after.json()["approval"]["evidence"]
    assert evidence["head_commit"] == "a" * 40
    assert evidence["base_commit"] == "b" * 40
    with factory["engine"].connect() as db:
        stored = db.execute(
            text("SELECT result FROM tensor_dev_missions WHERE id=:mid"),
            {"mid": mission_id},
        ).scalar_one()["evidence"]
    from services.mission_acceptance import approval_evidence_matches
    assert approval_evidence_matches(evidence, stored)
    assert not approval_evidence_matches(evidence, {**stored, "base_commit": "c" * 40})
    assert evidence["acceptance_criteria"] == criteria
    assert evidence["acceptance_criteria_sha256"] == digest
    assert evidence["acceptance_criteria_integrity"] == "verified"
    assert evidence["acceptance_criteria_status"] == "declared"

    with pytest.raises(DBAPIError):
        with factory["engine"].begin() as db:
            db.execute(
                text("UPDATE tensor_dev_missions SET acceptance_criteria = CAST(:criteria AS jsonb) WHERE id=:mid"),
                {"criteria": '[{"metric":"relative_error","target":"<0.30","tolerance":"0.001","criterion_id":"relative-error"}]',
                 "mid": mission_id},
            )


def test_legacy_mission_cannot_be_promoted_to_predeclared(factory):
    with factory["engine"].begin() as db:
        mission_id = db.execute(text("""
            INSERT INTO tensor_dev_missions (organization_id, goal, repo, acceptance_criteria_freeze_source)
            VALUES (1, 'legacy task', 'TensorPlatform', 'legacy_unfrozen') RETURNING id
        """)).scalar_one()
    criteria = '[{"criterion_id":"C001","statement":"retroactive"}]'
    digest = hashlib.sha256(json.dumps(
        json.loads(criteria), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    with pytest.raises(DBAPIError):
        with factory["engine"].begin() as db:
            db.execute(text("""
                UPDATE tensor_dev_missions
                SET acceptance_criteria=CAST(:criteria AS jsonb),
                    acceptance_criteria_sha256=:digest,
                    acceptance_criteria_frozen_at=now(),
                    acceptance_criteria_freeze_source='mission_created'
                WHERE id=:mid
            """), {"criteria": criteria, "digest": digest, "mid": mission_id})


@pytest.mark.parametrize("value", ["0" * 40, "a" * 39, "a" * 41, "g" * 40, "main", ""])
def test_complete_rejects_invalid_base_commit(factory, value):
    from api.tensor_missions import CompleteRequest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        CompleteRequest(claim_token="test-token", status="succeeded", base_commit=value)


def test_complete_allows_legacy_omission_without_fabricating_base(factory):
    from api.tensor_missions import CompleteRequest

    body = CompleteRequest(claim_token="test-token", status="succeeded")
    assert body.base_commit is None
