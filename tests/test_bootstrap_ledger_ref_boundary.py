"""Real filesystem controls for ledger-root evidence confinement."""
from types import SimpleNamespace

import pytest

from tools.bootstrap_ledger.stale import mark_stale, probe_refs


@pytest.mark.parametrize("kind,invalid", [
    ("relative", False), ("internal_link", False), ("missing", True),
    ("absolute_inside", True), ("absolute_outside", True),
    ("parent_escape", True), ("external_link", True),
    ("empty", True), ("loop", True),
])
def test_reference_boundary(tmp_path, kind, invalid):
    root = tmp_path / "root"
    root.mkdir()
    inside = root / "local.txt"
    inside.write_text("local", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    (root / "internal_link").symlink_to(inside)
    (root / "external_link").symlink_to(outside)
    (root / "loop").symlink_to("loop")
    ref = {
        "relative": "local.txt", "internal_link": "internal_link",
        "missing": "missing.txt", "absolute_inside": str(inside),
        "absolute_outside": str(outside), "parent_escape": "../outside.txt",
        "external_link": "external_link", "empty": "", "loop": "loop",
    }[kind]
    entry = SimpleNamespace(id="entry", refs=(ref,), half_life_days=None)
    assert probe_refs(entry, str(root)) == ([ref] if invalid else [])
    assert mark_stale([entry], str(root)) == (
        {"entry": [f"missing_ref:{ref}"]} if invalid else {}
    )


def test_file_is_not_a_ledger_root(tmp_path):
    root = tmp_path / "file.txt"
    root.write_text("not a directory", encoding="utf-8")
    entry = SimpleNamespace(id="entry", refs=(".",), half_life_days=None)
    assert mark_stale([entry], str(root)) == {"entry": ["missing_ref:."]}
