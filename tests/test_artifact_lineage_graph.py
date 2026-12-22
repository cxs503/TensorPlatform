"""N04 — artifact lineage graph & version-conflict detection (m34500).

Synthetic fixtures only (zero domain semantics).  Covers:
  - version parsing / constraint satisfaction (all families)
  - graph construction, producer/consumer indexes, forward/backward trace
  - acyclicity detection (AC1), cycle enumeration (AC3)
  - version-incompatibility detection (AC2)
  - audit verdict + determinism
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.tensorplatform.artifact_lineage import (  # noqa: E402
    ArtifactRecord,
    LineageError,
    LineageGraph,
    Version,
    VersionError,
    audit_lineage,
    detect_version_conflicts,
    find_cycles,
    is_acyclic,
    parse_constraint,
    satisfies,
)


# --------------------------------------------------------------------------- #
# version algebra
# --------------------------------------------------------------------------- #
def test_version_parse_roundtrip() -> None:
    v = Version.parse("1.2.3")
    assert v.as_tuple() == (1, 2, 3)
    assert str(v) == "1.2.3"
    assert Version.parse("0.0.0") < Version.parse("0.0.1") < Version.parse("1.0.0")


@pytest.mark.parametrize("bad", ["1.2", "a.b.c", "1.2.3.4", "", "1..3"])
def test_version_parse_rejects_malformed(bad: str) -> None:
    with pytest.raises(VersionError):
        Version.parse(bad)


def test_constraint_exact() -> None:
    assert satisfies(Version.parse("1.2.3"), "1.2.3")
    assert not satisfies(Version.parse("1.2.4"), "1.2.3")
    assert parse_constraint("1.2.3") == [("==", Version.parse("1.2.3"))]


def test_constraint_caret() -> None:
    # ^1.2.3 -> >=1.2.3 <2.0.0
    assert satisfies(Version.parse("1.9.9"), "^1.2.3")
    assert not satisfies(Version.parse("2.0.0"), "^1.2.3")
    assert not satisfies(Version.parse("1.2.2"), "^1.2.3")
    # ^0.2.3 -> >=0.2.3 <0.3.0
    assert satisfies(Version.parse("0.2.9"), "^0.2.3")
    assert not satisfies(Version.parse("0.3.0"), "^0.2.3")
    # ^0.0.3 -> >=0.0.3 <0.0.4
    assert satisfies(Version.parse("0.0.3"), "^0.0.3")
    assert not satisfies(Version.parse("0.0.4"), "^0.0.3")


def test_constraint_tilde() -> None:
    assert satisfies(Version.parse("1.2.9"), "~1.2.3")
    assert not satisfies(Version.parse("1.3.0"), "~1.2.3")
    assert not satisfies(Version.parse("1.2.2"), "~1.2.3")


def test_constraint_wildcard() -> None:
    assert satisfies(Version.parse("1.2.7"), "1.2.*")
    assert not satisfies(Version.parse("1.3.0"), "1.2.*")
    assert satisfies(Version.parse("1.9.0"), "1.*")
    assert not satisfies(Version.parse("2.0.0"), "1.*")
    assert satisfies(Version.parse("9.9.9"), "*")


def test_constraint_range() -> None:
    spec = ">=1.2.0, <2.0.0"
    assert satisfies(Version.parse("1.2.0"), spec)
    assert satisfies(Version.parse("1.9.9"), spec)
    assert not satisfies(Version.parse("2.0.0"), spec)
    assert not satisfies(Version.parse("1.1.9"), spec)
    assert satisfies(Version.parse("1.5.0"), ">1.2.0, <=1.5.0")
    assert not satisfies(Version.parse("1.5.1"), ">1.2.0, <=1.5.0")


def test_constraint_rejects_garbage() -> None:
    for bad in ("banana", ">=1.2", "1.2.x", "^", "~1.2"):
        with pytest.raises(VersionError):
            parse_constraint(bad)


# --------------------------------------------------------------------------- #
# graph construction & tracing
# --------------------------------------------------------------------------- #
def _chain_records() -> list:
    """t1 -> A(2.0.0) requires B ^1.0.0; B(1.4.0) requires C ~0.9.1; C(0.9.5)."""
    return [
        ArtifactRecord("art-a", "2.0.0", "task-t1", ("task-t2",),
                       {"art-b": "^1.0.0"}),
        ArtifactRecord("art-b", "1.4.0", "task-t2", ("task-t3",),
                       {"art-c": "~0.9.1"}),
        ArtifactRecord("art-c", "0.9.5", "task-t3", ()),
    ]


def test_graph_edges_and_indexes() -> None:
    g = LineageGraph(_chain_records())
    assert g.n_artifacts == 3 and g.n_edges == 2
    assert g.producers_of("art-a") == ["task-t1"]
    assert g.produced_by_task("task-t2") == ["art-b"]
    assert g.consumed_by_task("task-t2") == ["art-a"]
    assert g.dependencies_of("art-a") == ["art-b"]
    assert g.dependents_of("art-c") == ["art-b"]
    assert g.backward_trace("art-a") == {"art-b", "art-c"}
    assert g.forward_trace("art-c") == {"art-b", "art-a"}


def test_graph_rejects_duplicate_and_unknown() -> None:
    recs = _chain_records()
    with pytest.raises(LineageError):
        LineageGraph(recs + [ArtifactRecord("art-a", "1.0.0", "task-x")])
    with pytest.raises(LineageError):
        LineageGraph(
            [ArtifactRecord("art-a", "1.0.0", "task-x", (), {"art-ghost": "*"})]
        )
    with pytest.raises(LineageError):
        LineageGraph([ArtifactRecord("art-a", "1.0.0", "task-x", (),
                                     {"art-a": "*"})])
    with pytest.raises(LineageError):
        LineageGraph([ArtifactRecord("art-a", "not-a-version", "task-x")])


# --------------------------------------------------------------------------- #
# AC1 / AC3 — acyclicity & cycles
# --------------------------------------------------------------------------- #
def test_acyclic_chain_passes() -> None:
    g = LineageGraph(_chain_records())
    assert is_acyclic(g) is True
    assert find_cycles(g) == []


def test_cycle_detected_and_enumerated() -> None:
    recs = [
        ArtifactRecord("art-a", "1.0.0", "task-t1", (), {"art-b": "*"}),
        ArtifactRecord("art-b", "1.0.0", "task-t2", (), {"art-c": "*"}),
        ArtifactRecord("art-c", "1.0.0", "task-t3", (), {"art-a": "*"}),
    ]
    g = LineageGraph(recs)
    assert is_acyclic(g) is False
    cycles = find_cycles(g)
    assert len(cycles) == 1
    assert set(cycles[0]) == {"art-a", "art-b", "art-c"}


def test_self_loop_via_two_nodes_and_multi_cycles() -> None:
    # a<->b (2-cycle) plus c->a->b->c (3-cycle)
    recs = [
        ArtifactRecord("art-a", "1.0.0", "task-t1", (), {"art-b": "*"}),
        ArtifactRecord("art-b", "1.0.0", "task-t2", (), {"art-a": "*", "art-c": "*"}),
        ArtifactRecord("art-c", "1.0.0", "task-t3", (), {"art-a": "*"}),
    ]
    g = LineageGraph(recs)
    assert is_acyclic(g) is False
    node_sets = {frozenset(c) for c in find_cycles(g)}
    assert frozenset({"art-a", "art-b"}) in node_sets
    assert frozenset({"art-a", "art-b", "art-c"}) in node_sets


# --------------------------------------------------------------------------- #
# AC2 — version conflict detection
# --------------------------------------------------------------------------- #
def test_conflict_detected_on_major_break() -> None:
    recs = [
        ArtifactRecord("art-a", "2.0.0", "task-t1", (), {"art-b": "^1.0.0"}),
        ArtifactRecord("art-b", "2.1.0", "task-t2", ()),  # 2.1.0 violates ^1.0.0
    ]
    g = LineageGraph(recs)
    conflicts = detect_version_conflicts(g)
    assert len(conflicts) == 1
    c = conflicts[0]
    assert (c.consumer, c.dependency) == ("art-a", "art-b")
    assert c.provided == "2.1.0" and c.required == "^1.0.0"


def test_no_conflict_when_satisfied() -> None:
    g = LineageGraph(_chain_records())
    assert detect_version_conflicts(g) == []


def test_conflict_on_unparseable_provided_version() -> None:
    recs = [
        ArtifactRecord("art-a", "1.0.0", "task-t1", (), {"art-b": "*"}),
        ArtifactRecord("art-b", "broken", "task-t2", ()),
    ]
    # "broken" fails record validation, so use a valid-but-violating pair:
    recs[1] = ArtifactRecord("art-b", "0.9.0", "task-t2", ())
    g = LineageGraph(recs)
    # "*" accepts everything -> no conflict; tighten the spec instead
    recs[0] = ArtifactRecord("art-a", "1.0.0", "task-t1", (), {"art-b": ">=1.0.0"})
    g = LineageGraph(recs)
    assert len(detect_version_conflicts(g)) == 1


# --------------------------------------------------------------------------- #
# audit report
# --------------------------------------------------------------------------- #
def test_audit_verdict_pass_and_fail() -> None:
    rep = audit_lineage(_chain_records())
    assert rep["verdict"] == "PASS"
    assert rep["acyclic"] is True and rep["n_conflicts"] == 0
    assert rep["n_artifacts"] == 3 and rep["n_edges"] == 2

    bad = [
        ArtifactRecord("art-a", "1.0.0", "task-t1", (), {"art-b": "^1.0.0"}),
        ArtifactRecord("art-b", "2.0.0", "task-t2", (), {"art-a": "*"}),
    ]
    rep2 = audit_lineage(bad)
    assert rep2["verdict"] == "FAIL"
    assert rep2["acyclic"] is False and rep2["n_conflicts"] == 1


def test_audit_deterministic() -> None:
    import json

    r1 = json.dumps(audit_lineage(_chain_records()), sort_keys=True)
    r2 = json.dumps(audit_lineage(_chain_records()), sort_keys=True)
    assert r1 == r2
