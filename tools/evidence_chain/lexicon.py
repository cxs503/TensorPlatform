"""Domain-lexicon scanner (C7: zero domain semantics).

The scanner itself is domain-agnostic: it takes a *lexicon file* (a JSON
list of forbidden terms, injected as data) and a set of code paths, and
reports every hit (file, line, term). The lexicon is domain data — it lives
in config/, not in this module. The test asserts ``hits == 0`` over the
pipeline's own code + tests.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List


def load_lexicon(path: Path) -> List[str]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        terms = data.get("terms", [])
    else:
        terms = data
    out: List[str] = []
    for t in terms:
        t = str(t).strip()
        if t:
            out.append(t)
    return out


def scan_paths(terms: Iterable[str], paths: Iterable[Path]) -> List[Dict[str, Any]]:
    """Case-insensitive whole-word scan of text files for lexicon terms."""
    hits: List[Dict[str, Any]] = []
    patterns = [
        (t, re.compile(r"(?<![A-Za-z0-9_])" + re.escape(t) + r"(?![A-Za-z0-9_])", re.IGNORECASE))
        for t in terms
    ]
    for p in paths:
        p = Path(p)
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for term, pat in patterns:
                if pat.search(line):
                    hits.append({"file": str(p), "line": lineno, "term": term, "text": line.strip()[:120]})
    return hits


def scan_tree(terms: Iterable[str], root: Path, suffixes: tuple = (".py",)) -> List[Dict[str, Any]]:
    root = Path(root)
    files = [f for f in root.rglob("*") if f.suffix in suffixes and ".git" not in f.parts]
    return scan_paths(terms, files)
