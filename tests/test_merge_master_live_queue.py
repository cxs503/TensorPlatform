"""Regressions for live queue discovery and daemon acceptance refresh."""
from types import SimpleNamespace

import pytest

from tools.merge_master import cli
from tools.merge_master.providers import GitHubQueue


def test_recent_missions_supplement_live_pr_discovery(tmp_path):
    class GH:
        def open_prs(self, repo):
            return [{"number": 1}]

        def get_pr(self, repo, number):
            return {"status": 200, "json": {
                "number": number, "state": "open", "mergeable": True,
                "mergeable_state": "clean",
                "head": {"sha": "a" * 40}, "base": {"sha": "b" * 40, "ref": "main"},
            }}

    args = cli.build_parser().parse_args(["plan", "--outdir", str(tmp_path)])
    rec = cli._build_reconciler(
        args, {"gh": GH(), "ledger": object(), "audit": object()}, True,
        [{"repo": "TensorPlatform", "number": 2},
         {"repo": "TensorPlatform", "number": 1}])
    assert isinstance(rec.queue, GitHubQueue)
    assert [p.number for p in rec.queue.list_awaiting()] == [1, 2]


def test_explicit_empty_snapshot_does_not_expand_to_live_queue(tmp_path):
    args = cli.build_parser().parse_args([
        "plan", "--outdir", str(tmp_path), "--queue", "empty.json"])
    rec = cli._build_reconciler(
        args, {"gh": object(), "ledger": object(), "audit": object()}, True, [])
    assert isinstance(rec.queue, cli.FileQueue)
    assert rec.queue.list_awaiting() == []


def test_daemon_rejects_snapshot_instead_of_silently_ignoring_it():
    args = cli.build_parser().parse_args(["daemon", "--queue", "snapshot.json"])
    with pytest.raises(SystemExit, match="requires live PR discovery"):
        cli._guard(args)


def test_daemon_refreshes_ledger_before_each_recent_lookup(tmp_path, monkeypatch):
    opened = []
    looked_up = []
    used = []

    def open_environment(args):
        env = {"ledger": object(), "audit": object(), "gh": object()}
        opened.append(env)
        return env

    def recent(ledger, repos, limit):
        looked_up.append(ledger)
        return [{"repo": "TensorPlatform", "number": len(looked_up)}]

    def build(args, env, dry_run, entries):
        used.append((env["ledger"], entries, dry_run))
        report = SimpleNamespace(cycle=len(used), generated_at="now",
                                 dry_run=True, audit={},
                                 counts=lambda: {}, to_json=lambda: {})
        return SimpleNamespace(run_cycle=lambda **kw: report)

    monkeypatch.setattr(cli, "_ledger_and_audit", open_environment)
    monkeypatch.setattr(cli, "_recent_prs", recent)
    monkeypatch.setattr(cli, "_build_reconciler", build)
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    args = cli.build_parser().parse_args([
        "daemon", "--max-cycles", "2", "--include-recent", "1",
        "--outdir", str(tmp_path)])
    assert cli.cmd_daemon(args) == 0
    assert len(opened) == 2
    assert opened[0]["ledger"] is not opened[1]["ledger"]
    assert looked_up == [env["ledger"] for env in opened]
    assert [row[0] for row in used] == looked_up
    assert [row[1][0]["number"] for row in used] == [1, 2]
    assert all(row[2] for row in used)


# R77: exercise the real HTTP client and ledger, using an isolated local
# endpoint that reproduces the documented 200-row server clamp and id DESC.
@pytest.fixture
def ledger_http():
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlsplit
    from tools.merge_master.providers import PlatformLedger

    rows, requests = [], []
    control = {"fail_offset": None, "insert_at_offset": None, "repeat_insert": False}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def reply(self, status, payload):
            raw = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        def do_POST(self):
            if self.path != "/auth/login":
                return self.reply(404, {})
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            self.reply(200, {"access_token": "local-test-only"})
        def do_GET(self):
            u = urlsplit(self.path)
            if u.path != "/tensor/missions":
                return self.reply(404, {})
            q = parse_qs(u.query)
            limit, offset = int(q["limit"][0]), int(q["offset"][0])
            requests.append((limit, offset))
            if offset == control["fail_offset"]:
                return self.reply(503, {"error": "test outage"})
            if offset == control["insert_at_offset"]:
                rows.insert(0, _linked_mission(rows[0]["id"] + 1, 42, "failed", False))
                if not control["repeat_insert"]:
                    control["insert_at_offset"] = None
            self.reply(200, {"items": rows[offset:offset + min(limit, 200)],
                             "total": len(rows)})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        def make(**kwargs):
            return PlatformLedger(
                "http://127.0.0.1:%d" % server.server_port,
                "local-user", "local-password", **kwargs)
        yield rows, requests, control, make
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _linked_mission(mid, pr, status, accepted):
    return {"id": mid, "repo": "TensorPlatform", "status": status,
            "result": {"accepted": accepted, "decided_by": "local-review",
                       "pr_gate": {"repo": "TensorPlatform", "pr": pr}}}


@pytest.mark.parametrize("page_args", [{}, {"page": 500}])
def test_ledger_paginates_past_server_cap(ledger_http, page_args):
    rows, requests, _, make = ledger_http
    rows.extend({"id": mid, "result": {}} for mid in range(201, 1, -1))
    rows.append(_linked_mission(1, 42, "awaiting_pr_merge", True))
    record = make(**page_args).find("TensorPlatform", 42)
    assert record is not None and record.mission_id == 1
    assert requests == [(200, 0), (200, 200)]


@pytest.mark.parametrize("new_status,new_accepted,old_status,old_accepted", [
    ("failed", False, "succeeded", True),
    ("awaiting_pr_merge", True, "succeeded", True),
    ("running", False, "awaiting_pr_merge", True),
])
def test_ledger_never_replaces_newer_mission_with_old_acceptance(
        ledger_http, new_status, new_accepted, old_status, old_accepted):
    rows, _, _, make = ledger_http
    rows.extend([
        _linked_mission(9, 42, new_status, new_accepted),
        _linked_mission(3, 42, old_status, old_accepted),
    ])
    record = make(page=1).find("TensorPlatform", 42)
    assert record.mission_id == 9
    assert record.status == new_status
    assert record.accepted is new_accepted


def test_ledger_page_failure_is_not_a_successful_snapshot(ledger_http):
    rows, _, control, make = ledger_http
    rows.append(_linked_mission(9, 42, "succeeded", True))
    control["fail_offset"] = 1
    ledger = make(page=1)
    with pytest.raises(RuntimeError, match="task-system read failed"):
        ledger.find("TensorPlatform", 42)
    assert ledger._index is None


def test_ledger_retries_offset_shift_and_sees_newer_rejection(ledger_http):
    rows, requests, control, make = ledger_http
    rows.extend([_linked_mission(9, 42, "succeeded", True),
                 {"id": 3, "result": {}}])
    control["insert_at_offset"] = 1
    rec = make(page=1).find("TensorPlatform", 42)
    assert rec.mission_id == 10
    assert not rec.accepted
    assert requests == [(1, 0), (1, 1), (1, 0), (1, 1), (1, 2), (1, 3)]


def test_ledger_repeated_offset_shift_never_caches_mixed_snapshot(ledger_http):
    rows, requests, control, make = ledger_http
    rows.extend([_linked_mission(9, 42, "succeeded", True),
                 {"id": 3, "result": {}}])
    control["insert_at_offset"] = 1
    control["repeat_insert"] = True
    ledger = make(page=1)
    with pytest.raises(RuntimeError, match="mission ledger pagination changed"):
        ledger.find("TensorPlatform", 42)
    assert ledger._index is None
    assert requests == [(1, 0), (1, 1), (1, 0), (1, 1)]


def test_ledger_duplicate_ids_with_constant_total_are_not_accepted(ledger_http):
    rows, requests, _, make = ledger_http
    rows.extend([_linked_mission(9, 42, "succeeded", True),
                 {"id": 9, "result": {}}])
    ledger = make(page=1)
    with pytest.raises(RuntimeError, match="mission ledger pagination changed"):
        ledger.find("TensorPlatform", 42)
    assert ledger._index is None
    assert requests == [(1, 0), (1, 1), (1, 0), (1, 1)]


@pytest.mark.parametrize("decider", [True, 17, ["reviewer"], {"name": "reviewer"},
                                     None, False, "", "  "])
def test_live_ledger_invalid_decider_cannot_pass_acceptance(ledger_http, decider):
    from tools.merge_master.gates import gate_acceptance

    rows, _, _, make = ledger_http
    row = _linked_mission(9, 42, "awaiting_pr_merge", True)
    row["result"]["decided_by"] = decider
    row["result"]["report_id"] = 123
    rows.append(row)
    record = make().find("TensorPlatform", 42)
    assert record is not None
    assert not gate_acceptance(record).ok


def test_live_ledger_named_decider_preserved(ledger_http):
    from tools.merge_master.gates import gate_acceptance

    rows, _, _, make = ledger_http
    rows.append(_linked_mission(9, 42, "awaiting_pr_merge", True))
    record = make().find("TensorPlatform", 42)
    assert record.decided_by == "local-review"
    assert gate_acceptance(record).ok


@pytest.mark.parametrize("repo,pr", [("TensorPlatform", "042"),
                                    ("tensorplatform", 42),
                                    ("TENSORPLATFORM", "0042")])
def test_ledger_alias_cannot_hide_newer_denial(ledger_http, repo, pr):
    from tools.merge_master.gates import gate_acceptance

    rows, _, _, make = ledger_http
    newer = _linked_mission(9, pr, "revoked", False)
    newer["repo"] = repo
    newer["result"]["pr_gate"]["repo"] = repo
    rows.extend([newer, _linked_mission(3, 42, "succeeded", True)])
    ledger = make(page=1)
    for spelling in ("TensorPlatform", "tensorplatform"):
        record = ledger.find(spelling, 42)
        assert record.mission_id == 9
        assert not gate_acceptance(record).ok


def test_ledger_aliases_do_not_merge_distinct_prs(ledger_http):
    rows, _, _, make = ledger_http
    rows.extend([_linked_mission(9, "042", "revoked", False),
                 _linked_mission(3, 43, "succeeded", True)])
    ledger = make(page=1)
    assert ledger.find("TensorPlatform", 42).mission_id == 9
    assert ledger.find("TensorPlatform", 43).mission_id == 3


@pytest.mark.parametrize("pr", [True, 42.5, "42.5", "-42", " 42",
                                 False, 0, 0.0, [], {}])
def test_ledger_rejects_malformed_linked_pr_identity(ledger_http, pr):
    rows, _, _, make = ledger_http
    rows.extend([_linked_mission(9, pr, "revoked", False),
                 _linked_mission(3, 42, "succeeded", True)])
    ledger = make(page=1)
    with pytest.raises(RuntimeError, match="invalid linked PR identity"):
        ledger.find("TensorPlatform", 42)
    assert ledger._index is None

@pytest.mark.parametrize("flag,expected", [
    (True, True), (False, False), ("true", False), ("TRUE", False),
    ("True", False), (1, False), (0, False), (None, False),
    (["true"], False), ({"accepted": True}, False),
])
def test_live_ledger_preserves_boolean_acceptance_authority(ledger_http, flag, expected):
    from tools.merge_master.gates import gate_acceptance
    from tools.merge_master.model import PullRequest

    rows, _, _, make = ledger_http
    row = _linked_mission(9, 42, "awaiting_pr_merge", flag)
    row["result"]["evidence"] = {"head_commit": "a" * 40, "base_commit": "b" * 40}
    rows.append(row)
    record = make().find("TensorPlatform", 42)
    assert record.accepted is expected
    pr = PullRequest("TensorPlatform", 42, "a" * 40, base_sha="b" * 40)
    assert gate_acceptance(record, pr=pr).ok is expected


@pytest.mark.parametrize("row_repo,gate_repo", [
    ("TensorPlatform", "TensorPhysics"),
    ("TensorPhysics", "TensorPlatform"),
    (True, "TensorPlatform"),
    ("TensorPlatform", 7),
    (" ", "TensorPlatform"),
])
def test_record_rejects_ambiguous_repository_identity(row_repo, gate_repo):
    from tools.merge_master.providers import PlatformLedger

    row = _linked_mission(9, 42, "revoked", False)
    row["repo"] = row_repo
    row["result"]["pr_gate"]["repo"] = gate_repo
    with pytest.raises(RuntimeError, match="linked repositor"):
        PlatformLedger._record(row)


@pytest.mark.parametrize("row_repo,gate_repo", [
    ("TensorPlatform", "tensorplatform"),
    ("TensorPlatform", None),
    (None, "TensorPlatform"),
])
def test_record_preserves_unambiguous_repository_identity(row_repo, gate_repo):
    from tools.merge_master.providers import PlatformLedger

    row = _linked_mission(9, 42, "awaiting_pr_merge", True)
    row["repo"] = row_repo
    row["result"]["pr_gate"]["repo"] = gate_repo
    record = PlatformLedger._record(row)
    assert record.repo.casefold() == "tensorplatform"
    assert record.pr_number == 42
    assert record.accepted is True

@pytest.mark.parametrize("bad_result", [
    '{"accepted":false,', "not-json", [], False, 0, "null",
    '{"pr_gate":false}', {"pr_gate": []},
])
def test_unreadable_newer_result_cannot_expose_old_acceptance(ledger_http, bad_result):
    rows, _, _, make = ledger_http
    rows.extend([
        {"id": 9, "repo": "TensorPlatform", "status": "revoked",
         "result": bad_result},
        _linked_mission(3, 42, "succeeded", True),
    ])
    ledger = make(page=1)
    with pytest.raises(RuntimeError, match="invalid mission"):
        ledger.find("TensorPlatform", 42)
    assert ledger._index is None

    # Restore the actual newer denial and re-read it, not the old approval.
    rows[0] = _linked_mission(9, 42, "revoked", False)
    current = ledger.find_fresh("TensorPlatform", 42)
    assert current.mission_id == 9 and current.accepted is False


@pytest.mark.parametrize("empty_result", [None, "", {}, {"pr_gate": None}])
def test_legacy_empty_unlinked_result_remains_valid(ledger_http, empty_result):
    rows, _, _, make = ledger_http
    rows.extend([{"id": 9, "result": empty_result},
                 _linked_mission(3, 42, "succeeded", True)])
    assert make(page=1).find("TensorPlatform", 42).mission_id == 3


def test_valid_serialized_denial_is_not_hidden(ledger_http):
    import json
    rows, _, _, make = ledger_http
    newer = _linked_mission(9, 42, "revoked", False)
    newer["result"] = json.dumps(newer["result"])
    rows.extend([newer, _linked_mission(3, 42, "succeeded", True)])
    record = make(page=1).find("TensorPlatform", 42)
    assert record.mission_id == 9 and not record.accepted


@pytest.mark.parametrize("raw", [
    '{"accepted":false,"accepted":true,"pr_gate":{"pr":42}}',
    '{"pr_gate":{"pr":42},"pr_gate":{}}',
    '{"pr_gate":{"pr":42,"pr":43}}',
    '{"pr_gate":{"repo":"TensorPlatform","repo":"TensorPhysics","pr":42}}',
    '{"decided_by":"","decided_by":"reviewer","pr_gate":{"pr":42}}',
])
def test_duplicate_serialized_keys_cannot_override_ledger_evidence(ledger_http, raw):
    rows, _, _, make = ledger_http
    rows.extend([
        {"id": 9, "repo": "TensorPlatform", "status": "revoked", "result": raw},
        _linked_mission(3, 42, "succeeded", True),
    ])
    ledger = make(page=1)
    with pytest.raises(RuntimeError, match="invalid mission result JSON"):
        ledger.find("TensorPlatform", 42)
    assert ledger._index is None


def test_distinct_nested_json_objects_may_reuse_key_names(ledger_http):
    import json
    rows, _, _, make = ledger_http
    newer = _linked_mission(9, 42, "revoked", False)
    newer["result"]["evidence"] = {"pr": 42}
    newer["result"] = json.dumps(newer["result"])
    rows.extend([newer, _linked_mission(3, 42, "succeeded", True)])
    rec = make(page=1).find("TensorPlatform", 42)
    assert rec.mission_id == 9 and not rec.accepted


@pytest.mark.parametrize("missing,pr", [(None, 42), ("", "0042")])
def test_newer_unknown_repository_quarantines_only_matching_pr(ledger_http, missing, pr):
    rows, _, _, make = ledger_http
    newer = _linked_mission(9, pr, "revoked", False)
    newer["repo"] = missing
    newer["result"]["pr_gate"]["repo"] = missing
    rows.extend([newer, _linked_mission(5, 43, "succeeded", True),
                 _linked_mission(3, 42, "succeeded", True)])
    ledger = make(page=1)
    for repo in ("TensorPlatform", "TensorPhysics"):
        with pytest.raises(RuntimeError, match="unresolved linked repository identity"):
            ledger.find(repo, 42)
    assert ledger.find("TensorPlatform", 43).mission_id == 5
    rows[0] = _linked_mission(9, 42, "revoked", False)
    assert ledger.find_fresh("TensorPlatform", 42).accepted is False


def test_older_unknown_repository_does_not_hide_newer_known_record(ledger_http):
    rows, _, _, make = ledger_http
    older = _linked_mission(3, 42, "revoked", False)
    older["repo"] = None
    older["result"]["pr_gate"]["repo"] = None
    rows.extend([_linked_mission(9, 42, "succeeded", True), older])
    assert make(page=1).find("TensorPlatform", 42).mission_id == 9


def test_unlinked_unknown_repository_does_not_quarantine(ledger_http):
    rows, _, _, make = ledger_http
    newer = _linked_mission(9, None, "revoked", False)
    newer["repo"] = None
    newer["result"]["pr_gate"]["repo"] = None
    rows.extend([newer, _linked_mission(3, 42, "succeeded", True)])
    assert make(page=1).find("TensorPlatform", 42).mission_id == 3


@pytest.mark.parametrize("pr", [False, 0, []])
def test_invalid_pr_without_repo_is_not_silently_skipped(ledger_http, pr):
    rows, _, _, make = ledger_http
    newer = _linked_mission(9, pr, "revoked", False)
    newer["repo"] = None
    newer["result"]["pr_gate"]["repo"] = None
    rows.extend([newer, _linked_mission(3, 42, "succeeded", True)])
    ledger = make(page=1)
    with pytest.raises(RuntimeError, match="invalid linked PR identity"):
        ledger.find("TensorPlatform", 42)
    assert ledger._index is None


@pytest.mark.parametrize("primary,gate_repo", [
    (" TensorPlatform", " TensorPlatform"),
    ("TensorPlatform ", "TensorPlatform "),
    ("TensorPlatform\t", "TensorPlatform\t"),
    (" TensorPlatform", None),
    (None, "TensorPlatform "),
    ("TensorPlatform", "TensorPlatform "),
])
def test_padded_repository_quarantines_only_matching_pr(ledger_http, primary, gate_repo):
    rows, _, _, make = ledger_http
    newer = _linked_mission(9, 42, "revoked", False)
    newer["repo"] = primary
    newer["result"]["pr_gate"]["repo"] = gate_repo
    rows.extend([newer, _linked_mission(5, 43, "succeeded", True),
                 _linked_mission(3, 42, "succeeded", True)])
    ledger = make(page=1)
    with pytest.raises(RuntimeError, match="unresolved linked repository identity"):
        ledger.find("TensorPlatform", 42)
    assert ledger.find("TensorPlatform", 43).mission_id == 5
    rows[0] = _linked_mission(9, 42, "revoked", False)
    assert ledger.find_fresh("TensorPlatform", 42).accepted is False


def test_older_padded_repository_does_not_hide_newer_known_record(ledger_http):
    rows, _, _, make = ledger_http
    older = _linked_mission(3, 42, "revoked", False)
    older["repo"] = "TensorPlatform "
    older["result"]["pr_gate"]["repo"] = "TensorPlatform "
    rows.extend([_linked_mission(9, 42, "succeeded", True), older])
    assert make(page=1).find("TensorPlatform", 42).mission_id == 9
