"""Normalized duplicate detection and clustering for ledger entries.

Pipeline: normalize (NFKC + lowercase + punctuation strip + whitespace
collapse) -> pairwise similarity (``difflib.SequenceMatcher`` ratio on the
normalized strings) -> greedy star clustering with a similarity threshold
(default 0.82).

Clustering is deterministic: entries are processed in ledger order; an entry
joins the first existing cluster whose *representative* (first member) is
similar enough, otherwise it starts a new cluster.

Merging never deletes: for each multi-member cluster the newest entry
(largest ``(date, id)``) becomes canonical and every older member gets
``sup = canonical.id``. The append-only audit trail is preserved.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Iterable, Optional

from .entry import Entry

THRESHOLD = 0.82


def normalize(text: str) -> str:
    """Normalize an entry text for comparison.

    NFKC fold, lowercase, replace every non-word character with a space,
    collapse whitespace. Case / punctuation / spacing differences vanish.
    """
    t = unicodedata.normalize("NFKC", text).lower()
    t = re.sub(r"[^\w\s]", " ", t, flags=re.UNICODE)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def similarity(a: str, b: str) -> float:
    """Similarity in [0, 1] between two raw texts (compared after normalize)."""
    na, nb = normalize(a), normalize(b)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def cluster(entries: Iterable, threshold: float = THRESHOLD) -> list:
    """Greedy star clustering.

    Returns a list of clusters; each cluster is a list of entry ids.
    Single-member clusters are included (they are the "unique" entries).
    """
    entries = list(entries)
    clusters: list[list] = []  # each: [rep_entry, [ids...]]
    for e in entries:
        placed = False
        for cl in clusters:
            rep, ids = cl
            if similarity(rep.text, e.text) >= threshold:
                ids.append(e.id)
                placed = True
                break
        if not placed:
            clusters.append([e, [e.id]])
    return [ids for _, ids in clusters]


def merge(entries: list, clusters: Optional[list] = None, threshold: float = THRESHOLD) -> tuple:
    """Apply supersession merges for multi-member clusters.

    Returns ``(entries', report)`` where ``entries'`` is a new list of Entry
    objects (same order, ``sup`` updated on superseded members) and ``report``
    is a list of ``{"canonical": id, "superseded": [ids], "similarity": float}``.
    """
    if clusters is None:
        clusters = cluster(entries, threshold)
    by_id = {e.id: e for e in entries}
    report: list[dict] = []
    sup_map: dict[str, str] = {}
    for ids in clusters:
        if len(ids) < 2:
            continue
        members = [by_id[i] for i in ids]
        canonical = max(members, key=lambda e: (e.date, e.id))
        sims = [round(similarity(canonical.text, m.text), 4) for m in members if m.id != canonical.id]
        for m in members:
            if m.id != canonical.id:
                sup_map[m.id] = canonical.id
        report.append(
            {
                "canonical": canonical.id,
                "superseded": [i for i in ids if i != canonical.id],
                "similarity": min(sims) if sims else 1.0,
            }
        )
    out = []
    for e in entries:
        if e.id in sup_map and e.sup is None:
            e = Entry(
                id=e.id,
                date=e.date,
                scope=e.scope,
                trigger=e.trigger,
                text=e.text,
                refs=e.refs,
                half_life_days=e.half_life_days,
                sup=sup_map[e.id],
            )
        out.append(e)
    return out, report
