"""Transport regressions: CI input archives must survive pusher filtering intact.

All data below is synthetic transport test data, never capability evidence.
The actual grading/semantic checks are exercised by tests/evidence_collection.
No GitHub request, branch publication, or message is sent by this suite.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
module_spec = importlib.util.spec_from_file_location(
    "ci_evidence_pusher", ROOT / "ops/taskplane/tp_pusher.py")
pusher = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(pusher)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          text=True, capture_output=True).stdout.strip()


def bundle(root, source_commit="a" * 40, extra=None):
    archive = root / pusher.EVIDENCE_ARCHIVE
    archive.mkdir(parents=True, exist_ok=True)
    files = {"summary.json": b'{"test_only":true}\n',
             "ledger_view.json": b'{"test_only":"ledger"}\n',
             "opaque.item/acceptance.json": b'{"test_only":"acceptance"}\n',
             "opaque.item/criteria_table.md": b"Synthetic transport fixture\n"}
    files.update(extra or {})
    manifest = {"schema": "evidence_collection.archive.v1",
                "source_commit": source_commit, "files": {}}
    for name, raw in files.items():
        digest = hashlib.sha256(raw).hexdigest()
        obj = f"objects/{digest}.txt"
        (archive / obj).parent.mkdir(parents=True, exist_ok=True)
        (archive / obj).write_bytes(raw)
        manifest["files"][name] = {"sha256": digest, "size": len(raw), "object": obj}
    (archive / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return archive


def changes(root):
    return ["A\t" + p.relative_to(root).as_posix()
            for p in sorted((root / pusher.EVIDENCE_ARCHIVE).rglob("*")) if p.is_file()]


def test_raw_snapshot_blocks_whole_delivery_instead_of_silent_filter(tmp_path):
    for name in ("summary.json", "ledger_view.json", "opaque.item/acceptance.json"):
        required, error = pusher._evidence_preflight(
            tmp_path, ["M\ttools/a.py", "A\tartifacts/evidence_collection/" + name], set())
        assert not required
        assert error.startswith("evidence_archive_required:")


def test_hashed_archive_is_selected_with_unchanged_bytes(tmp_path):
    bundle(tmp_path)
    required, error = pusher._evidence_preflight(tmp_path, changes(tmp_path), set())
    assert error is None
    assert required
    for relative, raw in required.items():
        assert raw == (tmp_path / relative).read_bytes()


@pytest.mark.parametrize("damage", ["missing", "digest", "extra", "symlink", "traversal", "normalization"])
def test_invalid_archives_are_blocked_before_publication(tmp_path, damage):
    archive = bundle(tmp_path)
    manifest_path = archive / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    obj = archive / manifest["files"]["summary.json"]["object"]
    if damage == "missing":
        obj.unlink()
    elif damage == "digest":
        obj.write_text("changed")
    elif damage == "extra":
        (archive / "extra.txt").write_text("undeclared")
    elif damage == "symlink":
        raw = obj.read_bytes()
        obj.unlink()
        outside = tmp_path / "outside.txt"
        outside.write_bytes(raw)
        obj.symlink_to(outside)
    elif damage == "traversal":
        manifest["files"]["../escape"] = manifest["files"].pop("summary.json")
        manifest_path.write_text(json.dumps(manifest))
    else:
        bundle(tmp_path, extra={"note.txt": (pusher._S + " 集群").encode()})
    _, error = pusher._evidence_preflight(tmp_path, ["M\t" + pusher.EVIDENCE_ARCHIVE + "manifest.json"], set())
    assert error.startswith("evidence_archive_invalid:")


def test_archive_cannot_overwrite_newer_remote_evidence(tmp_path):
    bundle(tmp_path)
    _, error = pusher._evidence_preflight(tmp_path, changes(tmp_path),
        {pusher.EVIDENCE_ARCHIVE + "objects/remote.txt"})
    assert error.startswith("evidence_overlap:")


def test_archive_keeps_existing_size_limits(tmp_path, monkeypatch):
    bundle(tmp_path)
    monkeypatch.setattr(pusher, "MAX_EVIDENCE_BYTES", 1)
    _, error = pusher._evidence_preflight(tmp_path, changes(tmp_path), set())
    assert "bundle size limit" in error


def test_pusher_publishes_the_exact_buffer_it_verified(tmp_path, monkeypatch):
    archive = bundle(tmp_path)
    manifest = json.loads((archive / "manifest.json").read_text())
    obj = archive / manifest["files"]["summary.json"]["object"]
    original = obj.read_bytes()
    read_bytes = Path.read_bytes
    reads = []

    def racing_read(path):
        raw = read_bytes(path)
        if path == obj:
            reads.append(path)
            path.write_bytes(b"concurrent unverified replacement")
        return raw

    monkeypatch.setattr(Path, "read_bytes", racing_read)
    required, error = pusher._evidence_preflight(tmp_path, changes(tmp_path), set())
    assert error is None
    assert required[obj.relative_to(tmp_path).as_posix()] == original
    assert len(reads) == 1


@pytest.fixture
def repo(tmp_path, monkeypatch):
    git(tmp_path, "init", "-b", "main")
    git(tmp_path, "config", "user.name", "Synthetic test")
    git(tmp_path, "config", "user.email", "fixture@example.invalid")
    (tmp_path / "README.md").write_text("Synthetic transport test repo\n")
    git(tmp_path, "add", "README.md")
    git(tmp_path, "commit", "-m", "test baseline")
    base = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "remote", "add", "origin", "https://github.com/cxs503/TensorPlatform.git")
    git(tmp_path, "update-ref", "refs/remotes/origin/main", base)
    git(tmp_path, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    real_git = pusher.git

    def offline_git(wt, *args, **kwargs):
        if args[0] == "fetch":
            return subprocess.CompletedProcess(args, 1, "", "network disabled by test")
        return real_git(wt, *args, **kwargs)

    monkeypatch.setattr(pusher, "git", offline_git)
    calls = []

    def fake_gh(method, path, body=None):
        calls.append((method, path, body))
        if method == "GET" and "/git/ref/heads/" in path:
            return 200, {"object": {"sha": base}}
        if method == "GET" and "/git/commits/" in path:
            return 200, {"tree": {"sha": git(tmp_path, "rev-parse", base + "^{tree}")}}
        assert method == "POST", (method, path)
        return 201, {"sha": "b" * 40}

    monkeypatch.setattr(pusher, "gh", fake_gh)
    return tmp_path, base, calls


def test_api_push_never_publishes_code_without_filtered_snapshot(repo):
    root, _, calls = repo
    output = root / "artifacts/evidence_collection"
    output.mkdir(parents=True)
    (output / "summary.json").write_text('{"test_only":true}')
    (root / "implementation.py").write_text("VALUE = 1\n")
    ok, message = pusher.api_push(root, 99999, "synthetic test")
    assert not ok and message.startswith("evidence_archive_required:")
    assert not [c for c in calls if c[0] != "GET"]


def test_api_push_preserves_all_archived_bytes_and_filters_ordinary_outputs(repo):
    root, base, calls = repo
    archive = bundle(root, base)
    expected = {p.relative_to(root).as_posix(): p.read_bytes()
                for p in archive.rglob("*") if p.is_file()}
    (root / "artifacts").mkdir()
    (root / "artifacts/ordinary.json").write_text("{}")
    (root / "implementation.py").write_text("VALUE = 1\n")
    ok, message = pusher.api_push(root, 99999, "synthetic test")
    assert ok, message
    trees = [body for method, path, body in calls if method == "POST" and path.endswith("/git/trees")]
    assert len(trees) == 1
    delivered = {e["path"] for e in trees[0]["tree"]}
    assert delivered == set(expected) | {"implementation.py"}
    contents = [base64.b64decode(body["content"])
                for method, path, body in calls if method == "POST" and path.endswith("/git/blobs")]
    assert set(expected.values()) <= set(contents)


def test_replayed_outputs_do_not_break_archive_delivery_or_enter_git(repo):
    root, base, calls = repo
    (root / ".gitignore").write_text((ROOT / ".gitignore").read_text())
    archive = bundle(root, base)
    manifest = json.loads((archive / "manifest.json").read_text())
    for name, meta in manifest["files"].items():
        destination = root / pusher.LEGACY_EVIDENCE / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((archive / meta["object"]).read_bytes())
    (root / pusher.LEGACY_EVIDENCE / "verify.json").write_text('{"test_only":true}')
    ok, message = pusher.api_push(root, 99999, "synthetic test")
    assert ok, message
    files = git(root, "ls-files").splitlines()
    assert pusher.EVIDENCE_ARCHIVE + "manifest.json" in files
    assert not any(name.startswith(pusher.LEGACY_EVIDENCE) for name in files)


@pytest.mark.parametrize("archived", [False, True])
def test_new_ignored_collection_requires_matching_archive(repo, archived):
    root, base, calls = repo
    (root / ".gitignore").write_text((ROOT / ".gitignore").read_text())
    if archived:
        bundle(root, base)
    runtime = root / pusher.LEGACY_EVIDENCE
    runtime.mkdir(parents=True)
    (runtime / "summary.json").write_text('{"test_only":"new collection"}')
    (root / "implementation.py").write_text("VALUE = 1\n")
    ok, message = pusher.api_push(root, 99999, "synthetic test")
    assert not ok and message.startswith("evidence_archive_")
    assert not [c for c in calls if c[0] != "GET"]


def test_api_push_file_cap_cannot_truncate_archive(repo, monkeypatch):
    root, base, calls = repo
    bundle(root, base)
    monkeypatch.setattr(pusher, "MAX_FILES", 2)
    ok, message = pusher.api_push(root, 99999, "synthetic test")
    assert not ok and message.startswith("evidence_file_limit:")
    assert not [c for c in calls if c[0] != "GET"]


@pytest.mark.parametrize("response", [
    (503, {}),
    (200, {}),
    (200, {"files": [{"filename": f"unrelated/{i}.txt"} for i in range(300)]}),
])
def test_api_push_unknown_remote_overlap_cannot_mix_archive_versions(repo, monkeypatch, response):
    root, base, calls = repo
    bundle(root, base)
    original = pusher.gh

    def incomplete_comparison(method, path, body=None):
        if method == "GET" and "/git/ref/heads/" in path:
            return 200, {"object": {"sha": "c" * 40}}
        if method == "GET" and "/compare/" in path:
            return response
        return original(method, path, body)

    monkeypatch.setattr(pusher, "gh", incomplete_comparison)
    ok, message = pusher.api_push(root, 99999, "synthetic test")
    assert not ok and message.startswith("evidence_base_unknown:")
    assert not [c for c in calls if c[0] != "GET"]


def test_api_push_other_mission_filter_cannot_silently_drop_archive(repo):
    root, base, calls = repo
    archive = bundle(root, base)
    # Force one real existing filter to reject a critical member. The archive
    # itself remains transport-valid; no broad allow-list bypass is introduced.
    original = pusher.re.findall
    def mission_marker(pattern, text):
        return ["12345"] if pusher.EVIDENCE_ARCHIVE in text else original(pattern, text)
    from unittest.mock import patch
    with patch.object(pusher.re, "findall", mission_marker):
        ok, message = pusher.api_push(root, 99999, "synthetic test")
    assert not ok and message.startswith("evidence_filtered:")
    assert not [c for c in calls if c[0] != "GET"]
