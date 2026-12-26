"""Observed attempts, exercised through the real API and isolated PostgreSQL."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from mission_goals import regression_goal

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "backend/migrations/128_mission_execution_attempts.sql"


def _request(factory, method, path, *, ident=1, **kwargs):
    return factory["client"].request(
        method, "/api/v1/tensor/missions" + path,
        headers=factory["headers"](ident), **kwargs,
    )


def _create(factory):
    response = _request(factory, "POST", "", ident=2, json={
        "goal": regression_goal(
            "Preserve attempt identity through claim, heartbeat and submission.",
            test_claim_start_heartbeat_and_submission_keep_one_execution_identity,
        ),
        "repo": "factory-project", "runner": "native",
        "acceptance_criteria": [{
            "criterion_id": "single-active-attempt", "metric": "active_attempt_count",
            "target": "<=1", "tolerance": 0,
        }],
    })
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _claim(factory, mission_id, *, ident=3):
    response = _request(factory, "POST", "/claim", ident=ident, json={
        "agent_id": "attempt-worker", "runner": "native", "mission_id": mission_id,
    })
    assert response.status_code == 200, response.text
    return response.json()


def _start(factory, mission_id, token):
    response = _request(factory, "POST", f"/{mission_id}/start", ident=3,
                        json={"claim_token": token})
    assert response.status_code == 200, response.text


def _history(factory, mission_id, **params):
    response = _request(factory, "GET", f"/{mission_id}/attempts", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_claim_start_heartbeat_and_submission_keep_one_execution_identity(factory):
    mid = _create(factory)
    assert _history(factory, mid)["attempts"] == []
    claim = _claim(factory, mid)["mission"]
    aid = claim["attempt_id"]
    token = claim["claim_token"]
    assert str(uuid.UUID(aid)) == aid and aid != token
    assert claim["attempt_number"] == 1
    first = _history(factory, mid)["attempts"][0]
    assert first["status"] == "claimed"
    assert first["source"] == "claim"
    assert first["started_at"] is None and first["claimed_at"] is not None

    _start(factory, mid, token)
    beat = _request(factory, "POST", f"/{mid}/heartbeat", ident=3,
                    json={"claim_token": token, "progress": {"tool_calls": 2}})
    assert beat.status_code == 200, beat.text
    running = _history(factory, mid)
    assert len(running["attempts"]) == 1
    assert running["attempts"][0]["attempt_id"] == aid
    assert running["attempts"][0]["started_at"] is not None
    assert token not in json.dumps(running) and "claim_token" not in json.dumps(running)
    # A public audit identifier cannot authorize a worker mutation.
    forbidden = _request(factory, "POST", f"/{mid}/heartbeat", ident=3,
                         json={"claim_token": aid})
    assert forbidden.status_code == 403

    completed = _request(factory, "POST", f"/{mid}/complete", ident=3, json={
        "claim_token": token, "status": "succeeded", "acceptance": True,
        "summary": {"headline": "Protocol observation integration fixture"},
        "checks": {"exit_code": 0},
    })
    assert completed.status_code == 200, completed.text
    settled = _history(factory, mid)["attempts"][0]
    assert settled["status"] == "awaiting_acceptance"
    assert settled["finished_at"] is not None
    assert settled["end_reason"] == "submitted_for_acceptance"
    approval = factory["client"].post(
        f'/api/v1/tensor/approvals/{completed.json()["approval_id"]}/decide',
        headers=factory["headers"](1), json={"decision": "approved"},
    )
    assert approval.status_code == 200, approval.text
    accepted = _history(factory, mid)
    assert accepted["mission_status"] == "succeeded"
    assert accepted["attempts"][0] == settled  # Acceptance does not rewrite execution history.
    detail = _request(factory, "GET", f"/{mid}").json()
    assert detail["execution_attempt"] == settled


def test_reclaim_rotates_public_id_and_old_reports_cannot_touch_new_attempt(factory):
    mid = _create(factory)
    first = _claim(factory, mid)["mission"]
    _start(factory, mid, first["claim_token"])
    response = _request(factory, "POST", f"/{mid}/reclaim", ident=3,
                        json={"agent_id": "attempt-worker"})
    assert response.status_code == 200, response.text
    second = response.json()
    assert second["attempt_number"] == 2
    assert second["attempt_id"] not in (first["attempt_id"], second["claim_token"])
    history = _history(factory, mid)["attempts"]
    assert [item["attempt_number"] for item in history] == [2, 1]
    assert history[0]["source"] == "reclaim" and history[0]["finished_at"] is None
    assert history[1]["status"] == "superseded" and history[1]["end_reason"] == "reclaimed"
    for suffix, data in (("heartbeat", {"progress": {"tool_calls": 999}}),
                         ("complete", {"status": "failed"})):
        rejected = _request(factory, "POST", f"/{mid}/{suffix}", ident=3,
                            json={"claim_token": first["claim_token"], **data})
        assert rejected.status_code == 403, rejected.text
    assert _history(factory, mid)["attempts"] == history
    assert _request(factory, "POST", f"/{mid}/heartbeat", ident=3,
                    json={"claim_token": second["claim_token"]}).status_code == 200


def test_suspend_resume_and_stop_preserve_distinct_attempts(factory):
    mid = _create(factory)
    first = _claim(factory, mid)["mission"]
    _start(factory, mid, first["claim_token"])
    suspended = _request(factory, "POST", f"/{mid}/suspend", json={"reason": "inspect execution evidence"})
    assert suspended.status_code == 200, suspended.text
    old = _history(factory, mid)["attempts"][0]
    assert old["status"] == "suspended" and old["finished_at"] is not None
    assert _request(factory, "POST", f"/{mid}/heartbeat", ident=3,
                    json={"claim_token": first["claim_token"]}).status_code == 403
    assert _request(factory, "POST", f"/{mid}/resume", json={}).status_code == 200
    second = _claim(factory, mid)["mission"]
    assert second["attempt_number"] == 2 and second["attempt_id"] != first["attempt_id"]
    _start(factory, mid, second["claim_token"])
    assert _request(factory, "POST", f"/{mid}/stop", json={}).status_code == 200
    stopped = _history(factory, mid)["attempts"]
    assert stopped[0]["status"] == "stopped"
    assert stopped[0]["end_reason"] == "owner_stopped" and stopped[1] == old
    # Stop acknowledgements may arrive late; they must not edit the closed ledger.
    beat = _request(factory, "POST", f"/{mid}/heartbeat", ident=3,
                    json={"claim_token": second["claim_token"], "progress": {"tool_calls": 999}})
    assert beat.status_code == 200 and beat.json()["action"] == "stop"
    assert _history(factory, mid)["attempts"] == stopped


@pytest.mark.parametrize("status", ["failed", "revoked", "orphan", "awaiting_pr_merge"])
def test_direct_maintenance_transitions_also_settle_execution(factory, status):
    mid = _create(factory)
    token = _claim(factory, mid)["mission"]["claim_token"]
    _start(factory, mid, token)
    with factory["engine"].begin() as db:
        db.execute(text("UPDATE tensor_dev_missions SET status=:status, result=result || CAST(:patch AS jsonb) WHERE id=:mid"),
                   {"status": status, "patch": '{"stop_condition":"agent_lost"}', "mid": mid})
    result = _history(factory, mid)["attempts"][0]
    assert result["status"] == status and result["finished_at"] is not None
    if status == "failed":
        assert result["end_reason"] == "heartbeat_expired"
        refill = _request(factory, "POST", f"/{mid}/refill", json={"add_tool_calls": 2})
        assert refill.status_code == 200, refill.text
        next_claim = _claim(factory, mid)["mission"]
        assert next_claim["attempt_number"] == 2
        assert _history(factory, mid)["attempts"][1] == result


def test_claim_revocation_without_state_change_is_recorded(factory):
    mid = _create(factory)
    _claim(factory, mid)
    with factory["engine"].begin() as db:
        db.execute(text("UPDATE tensor_dev_missions SET claim_token=NULL WHERE id=:mid"), {"mid": mid})
    result = _history(factory, mid)["attempts"][0]
    assert result["status"] == "claim_revoked" and result["finished_at"] is not None


def test_history_is_tenant_scoped_and_paginated_without_secret_tokens(factory):
    mid = _create(factory)
    _claim(factory, mid)
    for _ in range(3):
        response = _request(factory, "POST", f"/{mid}/reclaim", ident=3,
                            json={"agent_id": "attempt-worker"})
        assert response.status_code == 200
    first = _history(factory, mid, limit=2)
    assert first["contract_version"] == 1 and first["history_scope"] == "observed_claims_only"
    assert [item["attempt_number"] for item in first["attempts"]] == [4, 3]
    assert first["has_more"] and first["next_before_attempt"] == 3
    second = _history(factory, mid, limit=2, before_attempt=first["next_before_attempt"])
    assert [item["attempt_number"] for item in second["attempts"]] == [2, 1]
    assert not second["has_more"] and second["next_before_attempt"] is None
    assert _request(factory, "GET", f"/{mid}/attempts", ident=7).status_code == 404
    assert factory["client"].get(f"/api/v1/tensor/missions/{mid}/attempts").status_code == 401
    assert _request(factory, "GET", f"/{mid}/attempts", params={"limit": 101}).status_code == 422


def test_concurrent_claims_and_reclaims_preserve_one_active_attempt(factory):
    mid = _create(factory)
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda _: _claim(factory, mid), range(2)))
    assert sum(item["claimed"] for item in claims) == 1
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(
            lambda _: _request(factory, "POST", f"/{mid}/reclaim", ident=3,
                               json={"agent_id": "attempt-worker"}), range(2)))
    assert all(response.status_code == 200 for response in replies)
    history = _history(factory, mid)["attempts"]
    assert [item["attempt_number"] for item in history] == [3, 2, 1]
    assert sum(item["finished_at"] is None for item in history) == 1
    assert {response.json()["attempt_id"] for response in replies} == {
        history[0]["attempt_id"], history[1]["attempt_id"],
    }


def test_settled_attempts_are_immutable_and_identity_cannot_be_reassigned(factory):
    mid = _create(factory)
    _claim(factory, mid)
    for statement in (
        "UPDATE tensor_mission_execution_attempts SET attempt_number=20 WHERE mission_id=:mid",
        "DELETE FROM tensor_mission_execution_attempts WHERE mission_id=:mid",
    ):
        with pytest.raises(DBAPIError):
            with factory["engine"].begin() as db:
                db.execute(text(statement), {"mid": mid})
    assert _request(factory, "POST", f"/{mid}/stop", json={}).status_code == 200
    with pytest.raises(DBAPIError, match="immutable"):
        with factory["engine"].begin() as db:
            db.execute(text("UPDATE tensor_mission_execution_attempts SET end_reason='rewritten' WHERE mission_id=:mid"), {"mid": mid})


def test_migration_is_idempotent_and_does_not_invent_historical_attempts(factory):
    with factory["engine"].begin() as db:
        db.execute(text("ALTER TABLE tensor_dev_missions DISABLE TRIGGER trg_record_mission_execution_attempt"))
        active_mid = db.execute(text("""
            INSERT INTO tensor_dev_missions (
                organization_id, goal, repo, runner, status, claim_token,
                claimed_by, claimed_user_id, heartbeat_at, created_at
            ) VALUES (1, 'legacy running execution', 'factory-project', 'native', 'running',
                      :token, 'legacy-worker', 3, now()-interval '1 minute', now()-interval '2 days')
            RETURNING id
        """), {"token": str(uuid.uuid4())}).scalar_one()
        closed_mid = db.execute(text("""
            INSERT INTO tensor_dev_missions (organization_id,goal,repo,status)
            VALUES (1,'legacy terminal execution','factory-project','failed') RETURNING id
        """)).scalar_one()
        db.execute(text("ALTER TABLE tensor_dev_missions ENABLE TRIGGER trg_record_mission_execution_attempt"))
    with factory["engine"].connect() as db:
        for _ in range(2):
            db.exec_driver_sql(MIGRATION.read_text(), execution_options={"no_parameters": True})
            db.commit()
    assert _history(factory, active_mid)["attempts"] == []
    assert _history(factory, closed_mid)["attempts"] == []
    with factory["engine"].begin() as db:
        db.execute(text("UPDATE tensor_dev_missions SET heartbeat_at=now() WHERE id=:mid"), {"mid": active_mid})
    legacy = _history(factory, active_mid)["attempts"][0]
    assert legacy["source"] == "legacy_observed"
    assert legacy["claimed_at"] is None and legacy["started_at"] is None
    assert legacy["observed_at"] is not None and legacy["finished_at"] is None
    with factory["engine"].begin() as db:
        db.execute(text("UPDATE tensor_dev_missions SET status='failed' WHERE id=:mid"), {"mid": active_mid})
    archived = _history(factory, active_mid)["attempts"][0]
    assert archived["started_at"] is None and archived["finished_at"] is not None
