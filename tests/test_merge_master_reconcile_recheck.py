"""Actual HTTP transport failure must leave durable recheck evidence."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from tools.merge_master.audit import AuditLog
from tools.merge_master.engine import Reconciler
from tools.merge_master.model import ACTION_LEAVE, PullRequest, Reason
from tools.merge_master.providers import PlatformLedger


@pytest.mark.parametrize("dry_run", [True, False])
def test_reconcile_failure_persists_exact_pins_without_replacing_receipts(tmp_path, dry_run):
    requests = []

    class UnavailableLedger(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            requests.append(self.path)
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            payload = b'{"detail":"private-response-marker"}'
            self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), UnavailableLedger)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    state_path = tmp_path / "state.json"
    audit_path = tmp_path / "audit.jsonl"
    pr = PullRequest(repo="TensorPlatform", number=821, head_sha="a" * 40,
                     base_sha="b" * 40, mergeable=True, mergeable_state="clean")
    receipt = {"sha": pr.head_sha, "action": "MERGE", "merge_commit": "c" * 40}
    pending = {"merge_commit": "c" * 40, "mission_id": 17}
    queue_key = "planned_queue" if dry_run else "queue"
    other_queue_key = "queue" if dry_run else "planned_queue"
    other_queue = {pr.key: {"sha": "d" * 40, "base_sha": "e" * 40,
                           "attempts": 7, "reasons": [Reason.QUALITY_RED]}}
    state_path.write_text(json.dumps({"decided": {pr.key: receipt},
                                      "writeback_pending": {pr.key: pending},
                                      other_queue_key: other_queue}))
    try:
        for attempt in (1, 2):
            ledger = PlatformLedger("http://127.0.0.1:%d" % server.server_port,
                                    "test-user", "test-password")
            reconciler = Reconciler(queue=None, ledger=ledger, checks=None,
                                   diffs=None, merger=None, audit=AuditLog(str(audit_path)),
                                   state_path=str(state_path), dry_run=dry_run)
            report = reconciler.run_cycle(prs=[pr])
            assert report.decisions[0].action == ACTION_LEAVE
            assert report.decisions[0].reasons == [Reason.MERGE_FAILED]
            assert report.decisions[0].detail == "engine error: reconcile_failed"
            state = json.loads(state_path.read_text())
            assert state[other_queue_key] == other_queue
            entry = state[queue_key][pr.key]
            assert entry["sha"] == pr.head_sha and entry["base_sha"] == pr.base_sha
            assert entry["attempts"] == attempt
            assert entry["reasons"] == [Reason.MERGE_FAILED]
            assert state["decided"][pr.key] == receipt
            assert state["writeback_pending"][pr.key] == pending
        assert requests == ["/auth/login", "/auth/login"]
        evidence = audit_path.read_text()
        assert "reconcile_failed" in evidence
        assert "task-system login failed" not in evidence
        assert "private-response-marker" not in evidence
        assert "test-password" not in evidence
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
