"""Run in a fresh process. Verify two resident leases against real Git and PostgreSQL."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory

from sqlalchemy import text

from github_exchange.dispatch_reuse import MISSIONS, build_mission, enqueue
from isolated_factory import isolated_factory

SOURCE = "backend/api/tensor_missions.py"
REPO = "cxs503/TensorPlatform"
AGENTS = "/api/v1/tensor/factory/agents"


def provision(client, headers):
    from database.config import engine
    from services.factory_bootstrap import provision_account
    from utils.jwt_utils import create_token_pair

    with engine.begin() as db:
        uid, org = db.execute(text(
            "SELECT id, organization_id FROM users WHERE username='integration_agent'")).one()
        reviewer = provision_account(db, organization_id=org, username="resident_review",
                                     role="AGENT", password=secrets.token_urlsafe(28))
    token = create_token_pair({"user_id": reviewer})["access_token"]

    def register(worker, user_id, role):
        spec = dict(worker_id=worker, user_id=user_id, role=role, model="gpt-6-sol")
        assert client.post(AGENTS, headers=headers("ENGINEER"), json=spec).status_code == 403
        result = client.post(AGENTS, headers=headers("ADMIN"), json=spec)
        sid = result.raise_for_status().json()["agent_session_id"]
        return dict(agent_session_id=sid, worker_role=role, model=spec["model"])

    pair = dict(executor=register("compiler", uid, "platform"),
                verifier=register("reviewer", reviewer, "verifier"))
    return pair, {"Authorization": "Bearer " + token}, register("self-review", uid, "verifier")


def main():
    if not __debug__:
        raise RuntimeError("assertions must be enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("platform", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()

    def git(*argv):
        return subprocess.check_output(["git", "-C", str(args.platform), *argv])

    pin = git("rev-parse", "HEAD").decode().strip()
    catalog = git("ls-tree", pin, SOURCE)
    blob = catalog.decode().split()[2]
    request = dict(work_package_id="compile-missions", repo=REPO, base_sha=pin,
                   goal="Compile the pinned mission API and verify the Git object.",
                   acceptance_criteria=["Compile the Git blob without syntax errors."],
                   repro_command=f"git show {pin}:{SOURCE} | python -c "
                                 "'import sys; compile(sys.stdin.buffer.read(), \"API\", \"exec\")'",
                   allowed_paths=[SOURCE])
    receipt = dict(schema="tensor.reuse-receipt/1", target_repo=REPO, target_sha=pin,
                   catalog_sha256=hashlib.sha256(catalog).hexdigest(),
                   findings=[dict(repo=REPO, path=SOURCE, snapshot_sha=pin,
                                  observed_sha=pin, state="located")],
                   decision="review_required", blockers=[], scientific_verdict=None,
                   authorization=False)
    admission = dict(schema="tensor.reuse-admission/1", target_repo=REPO, project="TensorPlatform",
                     problem_tree=["Resolve the Git tree", "Compile source", "Recheck blob ID"],
                     baseline_summary="A tracked Python API module is available for inspection.",
                     baseline_gap="Compilation and an independent blob check are still required.",
                     metrics=[dict(metric="compiled", target=1, tolerance=0)],
                     budget=dict(max_tool_calls=12, max_wall_seconds=180, max_tokens=4000))
    with TemporaryDirectory() as root, isolated_factory(
            {"TensorPlatform": args.platform}, root) as (client, headers):
        engineer, worker, viewer = headers("ENGINEER"), headers("AGENT"), headers("VIEWER")
        pair, reviewer, alternate = provision(client, headers)
        exe, ver = pair["executor"], pair["verifier"]

        def build(route):
            return build_mission(request, receipt, {REPO: pin},
                                 dict(admission, resident_binding=route))

        def post(actor, path, data, expected=200):
            r = client.post(MISSIONS + path, headers=actor, json=data)
            assert r.status_code == expected, (path, r.status_code, expected)
            return r.json()

        def read(mid):
            return client.get(f"{MISSIONS}/{mid}", headers=engineer).raise_for_status().json()

        body = build(pair)
        for actor in (viewer, worker):
            post(actor, "", body, 403)
        post(engineer, "", build(dict(pair, verifier=alternate)), 422)
        post(engineer, "", dict(body, base_ref="main"), 422)
        post(engineer, "", dict(body, **ver), 422)
        # Satisfy neither an edited command nor looser bounds with old frozen criteria.
        stale = build(pair)
        stale["acceptance_criteria"][-1]["tolerance"] = 1
        post(engineer, "", stale, 422)
        post(engineer, "", dict(body, goal=body["goal"].replace("git show ", "git cat-file ")), 422)
        post(engineer, "", dict(body, goal=request["goal"]), 422)
        post(engineer, "", dict(body, task_key=body["task_key"]+"-moved"), 422)
        mid = enqueue(client, body, engineer)["id"]
        assert enqueue(client, body, engineer)["idempotent"]

        def start(number, resident, principal, other):
            payload = dict(mission_id=number, agent_id="resident", runner="native",
                           model=resident["model"], claim_unassigned=True)
            assert not post(principal, "/claim", payload)["claimed"]
            claim = dict(payload, **resident)
            post(viewer, "/claim", claim, 403)
            post(other, "/claim", claim, 403)
            post(principal, "/claim", dict(claim, model="changed"), 409)
            row = post(principal, "/claim", claim)["mission"]
            assert row["id"] == number and row["base_ref"] == pin
            assert all(row[k] == v for k, v in resident.items())
            assert not post(principal, "/claim", claim)["claimed"]
            lease = dict(claim_token=row["claim_token"])
            post(other, f"/{number}/start", lease, 403)
            assert post(principal, f"/{number}/start", lease)["status"] == "running"
            return lease

        assert not post(reviewer, "/claim", dict(mission_id=mid, agent_id="reviewer",
                                                 claim_unassigned=True, **ver))["claimed"]
        lease = start(mid, exe, worker, reviewer)
        raw = git("cat-file", "blob", f"{pin}:{SOURCE}")
        compile(raw, SOURCE, "exec")
        sub = dict(parent_id=mid, **lease, repo="TensorPlatform", base_ref=pin,
                   model=ver["model"], role=ver["worker_role"], agent_session_id=ver["agent_session_id"],
                   goal="Independently verify the source against the pinned Git tree",
                   acceptance_criteria=[dict(metric="blob_matches", target=1, tolerance=0)])
        post(reviewer, "/dispatch", sub, 403)
        for change in (dict(agent_session_id=None), dict(agent_session_id=alternate["agent_session_id"]),
                       dict(role="platform"), dict(model="changed"), dict(base_ref="main"),
                       dict(acceptance_criteria=[])):
            post(worker, "/dispatch", dict(sub, **change), 422)
        for enabled in (False, True):
            client.patch(f"{AGENTS}/{ver['agent_session_id']}", headers=headers("ADMIN"),
                         json={"enabled": enabled}).raise_for_status()
            if not enabled:
                post(worker, "/dispatch", sub, 422)
        cid = post(worker, "/dispatch", sub)["id"]
        post(worker, "/dispatch", sub, 409)
        assert read(cid)["parent_mission_id"] == mid

        def finish(number, principal, token, checks):
            name = f"{number}.json"
            (Path(root) / name).write_text(json.dumps(dict(checks, pin=pin, blob=blob)))
            summary = dict(headline="Git verification", quality_gate=dict(passed=True, artifacts=[name]))
            done = post(principal, f"/{number}/complete", dict(
                **token, status="succeeded", acceptance=True, checks=checks,
                summary=summary, head_commit=pin))
            assert done["status"] == "awaiting_acceptance" and done["report_id"]
            assert read(number)["approval"]["status"] == "pending"
            post(principal, f"/{number}/heartbeat", token, 403)

        finish(mid, worker, lease, {"compiled": 1})
        assert not post(worker, "/claim", dict(mission_id=cid, agent_id="self-review",
                                               claim_unassigned=True, **alternate))["claimed"]
        review_lease = start(cid, ver, reviewer, worker)
        observed = git("show", f"{pin}:{SOURCE}")
        assert hashlib.sha1(b"blob %d\0" % len(observed) + observed).hexdigest() == blob
        finish(cid, reviewer, review_lease, {"blob_matches": 1})
        # Legacy unassigned missions retain model-only fanout, but cannot
        # direct work to an arbitrary session from the running worker.
        legacy = build_mission(dict(request, work_package_id="legacy-compile"), receipt,
                               {REPO: pin}, admission)
        number = enqueue(client, legacy, engineer)["id"]
        claimed = post(worker, "/claim", dict(mission_id=number, agent_id="ordinary"))["mission"]
        token = dict(claim_token=claimed["claim_token"])
        post(worker, f"/{number}/start", token)
        legacy_sub = dict(sub, parent_id=number, **token)
        post(worker, "/dispatch", legacy_sub, 422)
        del legacy_sub["agent_session_id"]
        legacy_child = read(post(worker, "/dispatch", legacy_sub)["id"])
        assert legacy_child["worker_role"] is None and legacy_child["agent_session_id"] is None
        proof = dict(source=pin, blob=blob, parent=mid, child=cid, approvals="pending",
                     generic_claim=False, impersonation=403, route_change=422, duplicate=409)
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(proof, indent=2) + "\n")
        print(json.dumps(proof))


if __name__ == "__main__":
    main()
