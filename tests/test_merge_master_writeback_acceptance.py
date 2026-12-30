"""Real loopback HTTP regression for post-merge mission writeback (no live merge)."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from tools.merge_master.audit import AuditLog
from tools.merge_master.engine import Reconciler
from tools.merge_master.model import ACTION_MERGE, Decision, PullRequest, Reason
from tools.merge_master.providers import PlatformLedger


@pytest.mark.parametrize("change", [
    "unchanged", "revoked", "missing", "new_mission", "new_checks", "http_error",
    "incomplete_receipt",
])
def test_writeback_rechecks_authority_after_cached_green(change, tmp_path):
    pr = PullRequest(repo="TensorPlatform", number=42, head_sha="a" * 40,
                     base_sha="b" * 40)
    row = {"id": 123, "repo": pr.repo, "status": "awaiting_pr_merge",
           "result": {"accepted": True, "decided_by": "independent-review",
                      "checks": "12 passed", "pr_gate": {"pr": pr.number},
                      "evidence": {"head_commit": "a" * 40, "base_commit": "b" * 40}}}
    state = {"items": [row], "error": False, "reads": 0, "posts": []}

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, value):
            data = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            if self.path == "/auth/login":
                self.send_json(200, {"access_token": "local-test-only"})
            elif (self.path == "/tensor/missions/123/pr-gate"
                  and self.headers.get("Authorization") == "Bearer local-test-only"):
                state["posts"].append(data)
                if change == "incomplete_receipt":
                    self.send_json(200, {"status": "succeeded"})
                else:
                    # Match backend/api/tensor_mission_lifecycle.py pr_gate_mission.
                    self.send_json(200, {"id": 123, "status": "succeeded",
                                         "pr_gate": {**data, "history": []}})
            else:
                self.send_json(404, {})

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
        assert ledger.find(pr.repo, pr.number).accepted
        assert state["reads"] == 1
        audit = AuditLog(str(tmp_path / "audit.jsonl"))
        state_path = tmp_path / "state.json"
        engine = Reconciler(queue=None, ledger=ledger, checks=None, diffs=None,
                            merger=None, audit=audit, state_path=str(state_path),
                            dry_run=False)
        d = Decision(pr=pr, action=ACTION_MERGE, mission_id=initial.mission_id,
                     mission_status=initial.status, merge_commit="b" * 40)
        engine._writeback(d, initial, "test local receipt")
        assert state["reads"] == 2
        events = audit.records()
        assert events[0]["kind"] == "pre_writeback_acceptance_recheck"
        assert events[0]["payload"]["gate"]["ok"] is (change in ("unchanged", "incomplete_receipt"))
        if change == "unchanged":
            assert len(state["posts"]) == 1
            assert state["posts"][0]["sha"] == pr.head_sha
            assert state["posts"][0]["state"] == "merged"
            assert d.mission_status == "succeeded"
            assert not d.reasons
        elif change == "incomplete_receipt":
            assert len(state["posts"]) == 1
            assert d.mission_status == "awaiting_pr_merge"
            assert d.action == ACTION_MERGE
            assert d.merge_commit == "b" * 40
            assert Reason.WRITEBACK_FAILED in d.reasons
            assert Reason.ACCEPTANCE_MISSING not in d.reasons
            receipt = json.loads(state_path.read_text())["writeback_pending"][pr.key]
            assert receipt["mission_id"] == 123
            assert receipt["sha"] == pr.head_sha
            assert receipt["merge_commit"] == d.merge_commit
            assert receipt["error"] == "writeback_receipt_unconfirmed"
        else:
            assert not state["posts"]
            assert d.action == ACTION_MERGE
            assert d.merge_commit == "b" * 40
            assert Reason.ACCEPTANCE_MISSING in d.reasons
            assert Reason.WRITEBACK_FAILED in d.reasons
            saved = json.loads(state_path.read_text())
            receipt = saved["writeback_pending"][pr.key]
            assert receipt["mission_id"] == 123
            assert receipt["sha"] == pr.head_sha
            assert receipt["merge_commit"] == d.merge_commit
            assert receipt["error"] == "acceptance_invalidated"
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
