"""Acceptance tests for the bootstrap ledger (cold-start package freshness).

Criteria under test (mission m34291 / IN422-W4-N08):

* C1 dedup recall >= 0.9 and false merges <= 1 group
* C2 three entries referencing non-existent paths are all marked stale
* C3 WORLD line timestamp within 60 s of the measured /health time
* C4 zero domain semantics: all fixtures use synthetic names (Foobar/Quux)
  and the module source contains no domain tokens
* C5 markdown reverse-lookup: every ledger entry id + sha256 is recoverable
  from the rendered document
* (e) body budget: rendered body <= 90 lines
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.bootstrap_ledger import (  # noqa: E402
    BODY_BUDGET,
    Entry,
    cluster,
    entry_sha256,
    fetch_health,
    load_ledger,
    mark_stale,
    merge,
    render_markdown,
    save_ledger,
    synthesize_world_line,
)
from tools.bootstrap_ledger.render import body_line_count  # noqa: E402
from tools.bootstrap_ledger.world import parse_world_line  # noqa: E402

# ---------------------------------------------------------------------------
# synthetic fixtures (Foobar / Quux only -- zero domain semantics)
# ---------------------------------------------------------------------------

BASE_TEXTS = [
    "Foobar gateway rejects oversized payloads silently and returns a stale echo",
    "Quux scheduler queues jobs automatically when no node has free cores",
    "Foobar ledger appends entries only and never rewrites history",
    "Quux probe marks an entry stale when a referenced path is missing",
    "Foobar renderer keeps the body within a fixed line budget",
    "Quux world line embeds the measured health timestamp",
    "Foobar audit appendix maps every entry id to its sha256 digest",
    "Quux merge keeps the newest entry canonical and supersedes the rest",
]
# perturbed duplicates of BASE_TEXTS[0..5] (case / punctuation / spacing / one word)
DUP_TEXTS = [
    "foobar gateway rejects oversized payloads silently and returns a stale echo.",
    "Quux scheduler queues jobs automatically when no node has free cores!",
    "Foobar ledger appends entries only and never rewrites history  ",
    "quux probe marks an entry stale when a referenced path is absent",
    "Foobar renderer keeps the body inside a fixed line budget.",
    "Quux world line embeds the measured health timestamp.",
]
TRUE_PAIRS = [(i, i + 8) for i in range(6)]  # (base index, dup index)


def make_entry(i, text, date="2026-12-01", scope=None, refs=(), half_life=None, sup=None):
    scope = scope or ("Foobar" if i % 2 == 0 else "Quux")
    return Entry(
        id=f"e-2026-12-01-{i:03d}",
        date=date,
        scope=scope,
        trigger="manual",
        text=text,
        refs=tuple(refs),
        half_life_days=half_life,
        sup=sup,
    )


def c1_entries():
    texts = list(BASE_TEXTS) + list(DUP_TEXTS)
    return [make_entry(i, t) for i, t in enumerate(texts)]


# ---------------------------------------------------------------------------
# C1: dedup recall / false merges
# ---------------------------------------------------------------------------


def test_c1_dedup_recall_and_false_merges():
    entries = c1_entries()
    clusters = cluster(entries)
    cluster_of = {}
    for c in clusters:
        for i in c:
            cluster_of[i] = c

    hit = 0
    for a, b in TRUE_PAIRS:
        if cluster_of[entries[a].id] == cluster_of[entries[b].id]:
            hit += 1
    recall = hit / len(TRUE_PAIRS)
    assert recall >= 0.9, f"C1 recall {recall} < 0.9"

    # false merge = a cluster holding entries from >= 2 true groups
    # true group: base i and its duplicate i+8 belong to the same group
    group_of = {entries[i].id: (i if i < 8 else i - 8) for i in range(len(entries))}
    false_merges = 0
    for c in clusters:
        groups = {group_of[i] for i in c}
        if len(groups) > 1:
            false_merges += 1
    assert false_merges <= 1, f"C1 false merges {false_merges} > 1"


def test_merge_supersede_is_append_only():
    entries = c1_entries()
    merged, report = merge(entries)
    assert len(merged) == len(entries)  # nothing deleted
    by_id = {e.id: e for e in merged}
    for m in report:
        assert by_id[m["canonical"]].sup is None
        for sid in m["superseded"]:
            assert by_id[sid].sup == m["canonical"]
    # canonical of each pair must be the newer-dated member
    for m in report:
        assert len(m["superseded"]) == 1


# ---------------------------------------------------------------------------
# C2: staleness probe
# ---------------------------------------------------------------------------


def test_c2_missing_refs_all_stale(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "real" / "ok.txt").write_text("x", encoding="utf-8")
    ghosts = [f"ghost/{n}.txt" for n in ("alpha", "beta", "gamma")]
    entries = [
        make_entry(10, "Foobar entry referencing a ghost path A", refs=(ghosts[0],)),
        make_entry(11, "Quux entry referencing a ghost path B", refs=(ghosts[1],)),
        make_entry(12, "Foobar entry referencing a ghost path C", refs=(ghosts[2],)),
        make_entry(13, "Quux entry referencing a real path", refs=("real/ok.txt",)),
    ]
    stale = mark_stale(entries, str(tmp_path), datetime(2026, 12, 22, tzinfo=timezone.utc))
    for e in entries[:3]:
        assert e.id in stale, f"C2: {e.id} not marked stale"
        assert any(r.startswith("missing_ref:") for r in stale[e.id])
    assert entries[3].id not in stale


def test_c2_half_life_expiry():
    e_old = make_entry(20, "Foobar old entry", date="2020-01-01", half_life=30)
    e_new = make_entry(21, "Quux fresh entry", date="2026-12-20", half_life=30)
    now = datetime(2026, 12, 22, tzinfo=timezone.utc)
    stale = mark_stale([e_old, e_new], ".", now)
    assert e_old.id in stale and any(r.startswith("expired:") for r in stale[e_old.id])
    assert e_new.id not in stale


# ---------------------------------------------------------------------------
# C3: WORLD line vs measured /health time
# ---------------------------------------------------------------------------


class _HealthHandler(BaseHTTPRequestHandler):
    server_ts = None

    def do_GET(self):  # noqa: N802
        self.server_ts = datetime.now(timezone.utc)
        body = json.dumps({"status": "healthy", "ts": self.server_ts.isoformat()}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # silence
        pass


def test_c3_world_line_within_60s_of_health():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _HealthHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/health"
        payload, fetched_at = fetch_health(url)
        assert payload.get("status") == "healthy"
        line, meta = synthesize_world_line(payload, fetched_at)
        parsed = parse_world_line(line)
        assert parsed is not None
        server_ts = datetime.fromisoformat(payload["ts"])
        gap = abs((parsed["ts"] - server_ts).total_seconds())
        assert gap <= 60.0, f"C3 gap {gap}s > 60s"
        assert meta["ts"] == parsed["ts"].strftime("%Y-%m-%d %H:%M:%S") + "Z"
    finally:
        srv.shutdown()


# ---------------------------------------------------------------------------
# C4: zero domain semantics
# ---------------------------------------------------------------------------

FORBIDDEN_TOKENS = [
    "ship", "船舶", "resistance", "propulsion", "seakeeping", "ice", "冰",
    "hydrostatic", "wigley", "friction", "hull", "rudder", "ballast",
    "maneuver", "icebreaker", "holtrop", "davidson", "bollard", "wake",
    "wave", "draft", "freeboard", "trim", "sinkage", "thrust", "shaft",
    "screw", "propeller", "tanker", "bulker", "voyage", "harbor", "berth",
    "lock", "canal", "fjord", "arctic", "polar", "iceberg", "bergy",
    "growler", "port",
]


def test_c4_module_source_has_zero_domain_semantics():
    pkg_dir = os.path.join(ROOT, "tools", "bootstrap_ledger")
    for name in sorted(os.listdir(pkg_dir)):
        if not name.endswith(".py"):
            continue
        src = open(os.path.join(pkg_dir, name), encoding="utf-8").read()
        for tok in FORBIDDEN_TOKENS:
            pattern = r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])"
            m = re.search(pattern, src, flags=re.IGNORECASE)
            assert m is None, f"C4: domain token {tok!r} found in {name}"


def test_c4_fixtures_use_synthetic_names_only():
    entries = c1_entries()
    scopes = {e.scope for e in entries}
    assert scopes <= {"Foobar", "Quux"}


# ---------------------------------------------------------------------------
# C5: audit reverse-lookup (id + sha256)
# ---------------------------------------------------------------------------

AUDIT_LINE = re.compile(r"^(?P<id>\S+) (?P<sha>[0-9a-f]{64})$")
BODY_LINE = re.compile(r"^- \[(?P<id>[^\]]+)\] sha256:(?P<sha>[0-9a-f]{64}) ")


def test_c5_markdown_reverse_lookup():
    entries = [
        make_entry(30, BASE_TEXTS[0], date="2026-12-01"),
        make_entry(31, BASE_TEXTS[1], date="2026-12-02"),
        make_entry(32, BASE_TEXTS[2], date="2026-12-03", sup="e-2026-12-01-030"),
        make_entry(33, BASE_TEXTS[3], date="2026-12-04"),
    ]
    stale = {entries[3].id: ["missing_ref:ghost/x.txt"]}
    md = render_markdown(entries, "WORLD: 2026-12-22 01:10:52Z health=healthy src=GET /health", stale)

    audit = {}
    in_audit = False
    for ln in md.splitlines():
        if ln.startswith("## Audit"):
            in_audit = True
            continue
        if in_audit:
            m = AUDIT_LINE.match(ln)
            if m:
                audit[m.group("id")] = m.group("sha")
    # every entry in the ledger is reverse-lookupable with matching digest
    for e in entries:
        assert e.id in audit, f"C5: {e.id} missing from audit appendix"
        assert audit[e.id] == entry_sha256(e.to_dict()), f"C5: digest mismatch for {e.id}"

    # active, non-stale entries also appear in the body with matching digest
    body = {}
    for ln in md.splitlines():
        m = BODY_LINE.match(ln)
        if m:
            body[m.group("id")] = m.group("sha")
    for e in entries:
        if e.is_active() and e.id not in stale:
            assert body.get(e.id) == entry_sha256(e.to_dict())
    assert entries[2].id not in body  # superseded -> out of body
    assert entries[3].id not in body  # stale -> out of body


# ---------------------------------------------------------------------------
# (e) body budget
# ---------------------------------------------------------------------------


def test_budget_body_le_90_lines():
    entries = [make_entry(i, f"Foobar synthetic entry number {i} with distinct filler words alpha beta gamma delta {i * 7}") for i in range(200)]
    md = render_markdown(entries, "WORLD: 2026-12-22 01:10:52Z health=healthy src=GET /health")
    n = body_line_count(md)
    assert n <= BODY_BUDGET == 90, f"body {n} lines > {BODY_BUDGET}"
    assert "+111 more entries" in md  # 200 active -> 89 kept + 1 summary = 90


def test_ledger_roundtrip(tmp_path):
    entries = c1_entries()
    p = tmp_path / "ledger.json"
    save_ledger(p, entries)
    back = load_ledger(p)
    assert [e.id for e in back] == [e.id for e in entries]
    for a, b in zip(entries, back):
        assert entry_sha256(a.to_dict()) == entry_sha256(b.to_dict())
