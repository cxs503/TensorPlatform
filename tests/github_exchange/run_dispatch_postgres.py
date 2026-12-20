"""Reproduce a public pinned numerical task inside a temporary real factory."""
import argparse
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from PIL import Image

from github_exchange.dispatch_reuse import build_mission, enqueue, MISSIONS
from isolated_factory import isolated_factory

HERE = Path(__file__).resolve().parent
CASE = Path("benchmarks/DEM-ICE-FLOE-ARCHIMEDES-DRAFT")
RESULT = CASE / "artifacts/results.json"
VERDICT = CASE / "verdict.json"
FIGURES = [CASE / "artifacts" / f"fig_{name}.png" for name in ("settling", "convergence")]


def load(name):
    return json.loads((HERE / name).read_bytes())


def stage(dem, out, revision):
    """Only materialize Git input bytes. Never copy a previous result."""
    def git(*args):
        return subprocess.check_output(["git", "-C", str(dem), *args])
    assert git("rev-parse", "HEAD").decode().strip() == revision
    for path in [CASE / "run.py", CASE / "make_figures.py", CASE / "case.json", *(
            p.relative_to(dem) for p in (dem / "src/tensordem").glob("*.py"))]:
        target = out / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(git("cat-file", "blob", f"{revision}:{path}"))
    assert not (out / VERDICT).exists() and not (out / RESULT).exists()


def run_worker(client, headers, mid, out, body):
    agent = headers("AGENT")
    def post(path, **fields):
        response = client.post(MISSIONS + path, headers=agent, json=fields)
        response.raise_for_status()
        return response.json()

    claim = dict(agent_id="bounded-reproduction", runner="native", mission_id=mid)
    row = post("/claim", **claim)["mission"]
    assert row["id"] == mid and row["base_ref"] == body["base_ref"]
    assert row["acceptance_criteria"] == body["acceptance_criteria"]
    assert row["attempt_id"] and not post("/claim", **claim)["claimed"]
    token = {"claim_token": row["claim_token"]}
    assert post(f"/{mid}/start", **token)["status"] == "running"
    assert post(f"/{mid}/heartbeat", progress={"stage": "solve"}, **token)["action"] == "continue"
    # Never execute text supplied by a work package. Use this fixed adapter.
    env = {k: os.environ[k] for k in ("PATH", "LANG", "HOME") if k in os.environ}
    env["PYTHONPATH"] = os.pathsep.join([str(out / "src"), *(
        p for p in sys.path if p and ("site-packages" in p or Path(p, "torch").is_dir()
                                      or Path(p, "numpy").is_dir()))])
    deadline = time.monotonic() + body["budget"]["max_wall_seconds"] - 15
    for script in ("run.py", "make_figures.py"):
        with subprocess.Popen([sys.executable, str(CASE / script)], cwd=out, env=env) as worker:
            try:
                while (remaining := deadline - time.monotonic()) > 0:
                    try:
                        assert worker.wait(timeout=min(15, remaining)) == 0
                        break
                    except subprocess.TimeoutExpired:
                        assert post(f"/{mid}/heartbeat", progress={"stage": script},
                                    **token)["action"] == "continue"
                else:
                    raise TimeoutError("worker budget exhausted")
            finally:
                if worker.poll() is None:
                    worker.kill()
    raw = (out / RESULT).read_bytes()
    r = json.loads(raw)
    verdict = json.loads((out / VERDICT).read_bytes())
    assert verdict["artifacts"] == list(map(str, [RESULT, *FIGURES]))
    assert all(verdict[k] == r[k] for k in ("mission_id", "verdict", "ref", "got", "tolerance"))
    for figure in FIGURES:
        with Image.open(out / figure) as image:
            assert image.format == "PNG"
            image.verify()
    assert r["model"]["n_steps"] == 10000 and r["tolerance"]["rel_tol"] == .05
    assert r["verdict"] == "PASS" and r["gates"] == dict(draft=True, freeboard=True, density_ratio=True)
    # Independent recomputation from public case values, v. solver-owned pass flag.
    refs = {"draft_analytic_m": 917/1025, "freeboard_analytic_m": 108/1025,
            "density_ratio": 917/1025}
    errors = {k: abs(r["got"][k]/v - 1) for k, v in refs.items()}
    assert all(math.isfinite(x) and x <= .05 for x in errors.values())
    observed = dict(zip(("draft_relative_error", "freeboard_relative_error",
                         "density_ratio_relative_error"), errors.values(), strict=True))
    metrics = [m for m in row["acceptance_criteria"] if "metric" in m]
    assert len(metrics) == len(observed) and {m["metric"] for m in metrics} == observed.keys()
    assert all(m["required"] and m["target"] == 0 and
               observed[m["metric"]] <= m["tolerance"] <= .05 for m in metrics)
    checks = {"steps": 10000, "relative_errors": errors, "source": row["base_ref"],
              "upstream_case_mission_id": r["mission_id"], "metrics": observed,
              "sha256": hashlib.sha256(raw).hexdigest(), "tolerance": .05}
    missing = client.post(f"{MISSIONS}/{mid}/complete", headers=agent, json=dict(
        **token, status="succeeded", acceptance=True, summary={
            "quality_gate": {"passed": True, "artifacts": ["missing.json"]}}))
    assert missing.status_code == 422 and "artifacts missing" in missing.json()["detail"]
    summary = {"headline": "Public pinned production-kernel integration run",
               "quality_gate": {"passed": True, "artifacts": [str(VERDICT), *verdict["artifacts"]]}}
    done = post(f"/{mid}/complete", **token, status="succeeded", acceptance=True,
                checks=checks, summary=summary, head_commit=row["base_ref"])
    assert done["status"] == "awaiting_acceptance" and done["report_id"]
    stale = client.post(f"{MISSIONS}/{mid}/heartbeat", headers=agent, json=token)
    assert stale.status_code == 403 and stale.json()["detail"] == "invalid claim token"
    audit = client.get(f"{MISSIONS}/{mid}", headers=headers("ADMIN")).raise_for_status().json()
    assert audit["approval"]["status"] == "pending"
    # A successful solver and a stored report cannot book an approved capability.
    delta = client.get(f"{MISSIONS}/{mid}/capability-delta", headers=headers("ENGINEER"))
    assert delta.status_code == 404 and delta.json()["detail"] == "capability delta not booked"
    evidence = audit["approval"]["evidence"]
    assert evidence["checks"] == checks and evidence["server_quality_audit"]["artifacts_ok"]
    assert evidence["acceptance_criteria_sha256"] == row["acceptance_criteria_sha256"]
    return dict(status=done["status"], report_id=done["report_id"],
                pending_delta_status=delta.status_code,
                stale_lease_status=stale.status_code, missing_evidence_status=missing.status_code,
                attempt_id=row["attempt_id"], approval_status=audit["approval"]["status"],
                solver=checks, observed=r["got"])


def main():
    if not __debug__:
        raise RuntimeError("assertions must be enabled")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("dem", type=Path)
    args.add_argument("evidence", type=Path)
    a = args.parse_args()
    data = load("reuse_public_reference.json")
    body = build_mission(**data, admission=load("dispatch_public_admission.json"))
    with TemporaryDirectory(prefix="pinned-solve-") as tmp:
        out = Path(tmp)
        stage(a.dem, out, body["base_ref"])
        with isolated_factory({body["repo"]: a.dem}, out) as (client, headers):
            assert client.post(MISSIONS, headers=headers("VIEWER"), json=body).status_code == 403
            engineer = headers("ENGINEER")
            queued = enqueue(client, body, engineer)
            mid = queued["id"]
            assert queued["status"] == "queued" and not queued["idempotent"]
            replay = enqueue(client, body, engineer)
            assert replay["id"] == mid and replay["idempotent"]
            collision = {**body, "goal": body["goal"] + " changed"}
            assert client.post(MISSIONS, headers=engineer, json=collision).status_code == 409
            changed = deepcopy(body)
            changed["acceptance_criteria"][-1]["tolerance"] = .04
            conflict = client.post(MISSIONS, headers=engineer, json=changed)
            assert conflict.status_code == 409
            completed = run_worker(client, headers, mid, out, body)
            proof = {"environment": "temporary PostgreSQL + in-process production factory API",
                     "dispatch": queued, "replay_idempotent": True, "collision_status": 409,
                     "criteria_change_status": conflict.status_code,
                     "viewer_status": 403, "result": completed}
            for file in [RESULT, VERDICT, *FIGURES]:
                (a.evidence / file).parent.mkdir(parents=True, exist_ok=True)
                (a.evidence / file).write_bytes((out / file).read_bytes())
            (a.evidence / "dispatch.json").write_text(json.dumps(proof, indent=2) + "\n")
            print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
