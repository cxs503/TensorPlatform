"""Run the real artifact gate against controlled GitHub responses (no writes)."""
import ast
import re
import urllib.parse
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "ops/taskplane/merge_governor.py"
HEAD, BLOB = "a" * 40, "b" * 40


def evaluate(*, files=None, count=None, detail_status=200, page_status=200,
             blob_status=200, blob_sha=BLOB, size=4096, final_head=HEAD):
    if files is None:
        files = [{"filename": "outputs/result.npz", "status": "added", "sha": BLOB}]
    calls = []
    details = 0

    def api(url):
        nonlocal details
        calls.append(url)
        if "/contents/" in url:
            return blob_status, {"type": "file", "sha": blob_sha,
                                 "size": size if "?ref=" in url else 1}
        if "/files?" in url:
            page = int(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("page", [1])[0])
            return page_status, files[(page - 1) * 100:page * 100]
        details += 1
        return detail_status, {"head": {"sha": HEAD if details == 1 else final_head},
                               "changed_files": len(files) if count is None else count}

    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name == "pr_artifact_bytes")
             or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ART_RE" for t in n.targets))]
    ns = dict(api=api, re=re, urllib=urllib)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), ns)
    fn = ns["pr_artifact_bytes"]
    # Allows running the same regression against the historical signature.
    args = ("R", 7, 200, HEAD) if fn.__code__.co_argcount == 4 else ("R", 7, 200)
    return fn(*args), calls


def test_exact_head_blob_not_default_branch():
    (total, _), calls = evaluate()
    assert total == 4096
    assert any("?ref=" + HEAD in url for url in calls)


def test_page_two_large_artifact():
    files = [{"filename": "src/f%d.py" % i, "status": "added"} for i in range(100)]
    files.append({"filename": "outputs/big.npz", "status": "added", "sha": BLOB})
    (total, _), _ = evaluate(files=files, size=300 * 1024)
    assert total > 200 * 1024


@pytest.mark.parametrize("kwargs", [dict(detail_status=503), dict(page_status=503), dict(blob_status=404),
                                    dict(blob_sha="c" * 40), dict(count=2), dict(final_head="c" * 40),
                                    dict(size=-1), dict(count=3001)])
def test_unknown_evidence_holds(kwargs):
    (total, _), _ = evaluate(**kwargs)
    assert total == -1


def test_removed_artifact_not_counted():
    (total, _), calls = evaluate(files=[{"filename": "outputs/deleted.npz", "status": "removed"}])
    assert total == 0
    assert not any("/contents/" in url for url in calls)


def test_duplicate_filename_holds():
    f = {"filename": "outputs/result.npz", "status": "added", "sha": BLOB}
    (total, _), _ = evaluate(files=[f, f])
    assert total == -1
