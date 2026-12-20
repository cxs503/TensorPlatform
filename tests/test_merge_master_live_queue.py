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
