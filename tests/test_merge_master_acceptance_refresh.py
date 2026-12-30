"""Real HTTP transport and production ledger/gate regression (no live merge)."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from tools.merge_master.acceptance_refresh import refresh_acceptance
from tools.merge_master.model import PullRequest, Reason
from tools.merge_master.providers import PlatformLedger


@pytest.mark.parametrize("change", [
    "unchanged", "revoked", "missing", "new_mission", "new_checks", "http_error",
    "new_head_evidence", "new_metric", "new_type", "removed_evidence", "reordered_evidence",
])
def test_refresh_acceptance_reads_authoritative_http_after_cached_green(change):
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40, base_sha="b" * 40)
    row = {"id": 123, "repo": pr.repo, "status": "awaiting_pr_merge",
           "result": {"accepted": True, "decided_by": "independent-review",
                      "checks": "12 passed", "pr_gate": {"pr": pr.number},
                      "evidence": {"head_commit": "a" * 40, "base_commit": "b" * 40,
                                   "metrics": {"error": 0.01, "converged": True}}}}
    state = {"items": [row], "error": False, "reads": 0}

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, value):
            data = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            if self.path != "/auth/login":
                self.send_json(404, {})
                return
            self.send_json(200, {"access_token": "local-test-only"})

        def do_GET(self):
            if (self.path != "/tensor/missions?limit=200&offset=0"
                    or self.headers.get("Authorization") != "Bearer local-test-only"):
                self.send_json(404, {})
                return
            state["reads"] += 1
            if state["error"]:
                self.send_json(503, {})
            else:
                self.send_json(200, {"items": state["items"], "total": len(state["items"])})

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        ledger = PlatformLedger("http://127.0.0.1:%d" % server.server_port, "test", "test")
        initial = ledger.find(pr.repo, pr.number)
        assert initial.accepted and state["reads"] == 1
        snapshot = initial.to_json()
        if change == "revoked":
            row["result"]["accepted"] = False
        elif change == "missing":
            state["items"] = []
        elif change == "new_mission":
            row["id"] += 1
        elif change == "new_checks":
            row["result"]["checks"] = "12 passed, 1 failed"
        elif change == "http_error":
            state["error"] = True
        elif change == "new_head_evidence":
            row["result"]["evidence"]["head_commit"] = "b" * 40
        elif change == "new_metric":
            row["result"]["evidence"]["metrics"]["error"] = 0.5
        elif change == "new_type":
            row["result"]["evidence"]["metrics"]["converged"] = 1
        elif change == "removed_evidence":
            del row["result"]["evidence"]
        elif change == "reordered_evidence":
            row["result"]["evidence"] = dict(reversed(list(row["result"]["evidence"].items())))
        assert ledger.find(pr.repo, pr.number).accepted
        assert state["reads"] == 1
        gate, current = refresh_acceptance(ledger, pr, snapshot)
        assert state["reads"] == 2
        assert len(snapshot["evidence_sha256"]) == 64
        assert "evidence" not in snapshot
        assert gate.ok is (change in ("unchanged", "reordered_evidence"))
        if change in ("unchanged", "reordered_evidence"):
            assert current.to_json() == snapshot
        else:
            assert gate.evidence["reason"] in (Reason.ACCEPTANCE_MISSING, Reason.NO_MISSION)
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
