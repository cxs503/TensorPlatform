"""Reproduce a public pinned numerical task inside a temporary real factory."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from github_exchange.dispatch_reuse import build_mission, enqueue, MISSIONS
from isolated_factory import isolated_factory

HERE = Path(__file__).resolve().parent
CASE = Path("benchmarks/DEM-ICE-FLOE-ARCHIMEDES-DRAFT")


def load(name):
    return json.loads((HERE / name).read_bytes())


def stage(dem, out, revision):
    """Only materialize Git input bytes. Never copy a previous result."""
    def git(*args):
        return subprocess.check_output(["git", "-C", str(dem), *args])
    assert git("rev-parse", "HEAD").decode().strip() == revision
    for path in [CASE / "run.py", CASE / "case.json", *(
            p.relative_to(dem) for p in (dem / "src/tensordem").glob("*.py"))]:
        target = out / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(git("cat-file", "blob", f"{revision}:{path}"))
    assert not (out / CASE / "verdict.json").exists()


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
    with subprocess.Popen([sys.executable, str(CASE / "run.py")], cwd=out, env=env) as worker:
        try:
            for _ in range(18):
                try:
                    code = worker.wait(timeout=15)
                    break
                except subprocess.TimeoutExpired:
                    assert post(f"/{mid}/heartbeat", progress={"stage":"solve"},
                                **token)["action"] == "continue"
            else:
                raise TimeoutError("worker budget exhausted")
        finally:
            if worker.poll() is None:
                worker.kill()
    assert code == 0
    result_path = CASE / "artifacts/results.json"
    raw = (out / result_path).read_bytes()
    r = json.loads(raw)
    assert r["model"]["n_steps"] == 10000 and r["tolerance"]["rel_tol"] == .05
    assert r["verdict"] == "PASS" and all(r["gates"].values())
    # Independent recomputation from public case values, v. solver-owned pass flag.
    refs = {"draft_analytic_m": 917/1025, "freeboard_analytic_m": 108/1025,
            "density_ratio": 917/1025}
    errors = {k: abs(r["got"][k]/v - 1) for k, v in refs.items()}
    assert all(math.isfinite(x) and x <= .05 for x in errors.values())
    checks = {"steps": 10000, "relative_errors": errors, "source": row["base_ref"],
              "sha256": hashlib.sha256(raw).hexdigest(), "tolerance": .05}
    summary = {"headline": "Public pinned production-kernel integration run",
               "quality_gate": {"passed": True, "artifacts": [str(result_path)]}}
    done = post(f"/{mid}/complete", **token, status="succeeded", acceptance=True,
                checks=checks, summary=summary, head_commit=row["base_ref"])
    assert done["status"] == "awaiting_acceptance" and done["report_id"]
    audit = client.get(f"{MISSIONS}/{mid}", headers=headers("ADMIN")).raise_for_status().json()
    assert audit["approval"]["status"] == "pending"
    evidence = audit["approval"]["evidence"]
    assert evidence["checks"] == checks and evidence["server_quality_audit"]["artifacts_ok"]
    assert evidence["acceptance_criteria_sha256"] == row["acceptance_criteria_sha256"]
    return dict(status=done["status"], report_id=done["report_id"],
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
            completed = run_worker(client, headers, mid, out, body)
            proof = {"environment": "temporary PostgreSQL + in-process production factory API",
                     "dispatch": queued, "replay_idempotent": True, "collision_status": 409,
                     "viewer_status": 403, "result": completed}
            for file in [CASE / "artifacts/results.json", CASE / "verdict.json"]:
                (a.evidence / file).parent.mkdir(parents=True, exist_ok=True)
                (a.evidence / file).write_bytes((out / file).read_bytes())
            (a.evidence / "dispatch.json").write_text(json.dumps(proof, indent=2) + "\n")
            print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
