"""Tests for DAG data dependency detection module.

Covers:
* Key extraction and normalisation (keys.py)
* Graph construction and analysis (graph.py)
* Dependency detection (detect.py)
* Replay logic (replay.py)
* CLI helpers (cli.py)

P7: ≥25 tests, all green.
"""
from __future__ import annotations

import json
import copy
import time
import pytest
from typing import Any, Dict, List

from tools.dag_data_dependency.keys import (
    normalise_key,
    extract_keys_from_document,
    extract_keys_from_metrics,
    extract_node_output_keys,
    extract_node_input_keys,
    extract_all_node_keys,
    KeySet,
)
from tools.dag_data_dependency.graph import (
    DependencyGraph,
    DependencyState,
    Edge,
    NodeInfo,
    build_graph_from_plan,
    build_graph_from_nodes_and_edges,
)
from tools.dag_data_dependency.detect import (
    DetectionResult,
    detect_dependencies,
    detect_plan_dependencies,
    detect_all_plan_dependencies,
    compute_summary,
)
from tools.dag_data_dependency.replay import (
    ReplayResult,
    replay_pair,
    extract_values_from_artifact,
    get_nested_value,
    merge_artifacts,
    set_nested_value,
    _parse_key_path,
)
from tools.dag_data_dependency.cli import load_plan, get_mock_plan, generate_mock_plans


# ===================================================================
# keys.py tests
# ===================================================================

class TestNormaliseKey:
    def test_basic(self):
        assert normalise_key("foo.bar") == "foo.bar"

    def test_whitespace(self):
        assert normalise_key("  foo  ") == "foo"

    def test_hyphens(self):
        assert normalise_key("foo-bar") == "foo.bar"

    def test_underscores(self):
        assert normalise_key("foo_bar") == "foo.bar"

    def test_spaces(self):
        assert normalise_key("foo bar") == "foo.bar"

    def test_multiple_dots(self):
        assert normalise_key("foo..bar") == "foo.bar"

    def test_leading_trailing_dots(self):
        assert normalise_key(".foo.") == "foo"

    def test_empty(self):
        assert normalise_key("") == ""

    def test_case_insensitive(self):
        assert normalise_key("FOO.Bar") == "foo.bar"


class TestExtractKeysFromDocument:
    def test_flat_dict(self):
        doc = {"a": 1, "b": 2}
        keys = extract_keys_from_document(doc)
        assert "a" in keys
        assert "b" in keys

    def test_nested_dict(self):
        doc = {"x": {"y": {"z": 3}}}
        keys = extract_keys_from_document(doc)
        assert "x.y.z" in keys

    def test_list(self):
        doc = {"items": [1, 2]}
        keys = extract_keys_from_document(doc)
        assert "items[0]" in keys
        assert "items[1]" in keys

    def test_scalar(self):
        keys = extract_keys_from_document(42)
        assert keys == []

    def test_mixed(self):
        doc = {"a": 1, "b": {"c": 2}}
        keys = extract_keys_from_document(doc)
        assert "a" in keys
        assert "b.c" in keys


class TestExtractKeysFromMetrics:
    def test_single_metric(self):
        metrics = [{"key": "foo.bar"}]
        keys = extract_keys_from_metrics(metrics)
        assert keys == ["foo.bar"]

    def test_multiple_metrics(self):
        metrics = [{"key": "a"}, {"key": "b"}]
        keys = extract_keys_from_metrics(metrics)
        assert set(keys) == {"a", "b"}

    def test_empty_metrics(self):
        assert extract_keys_from_metrics([]) == []

    def test_missing_key(self):
        metrics = [{}]
        assert extract_keys_from_metrics(metrics) == []


class TestKeySet:
    def test_creation(self):
        ks = KeySet(keys=("a", "b"))
        assert ks.keys == ("a", "b")

    def test_contains(self):
        ks = KeySet(keys=("a", "b"))
        assert "a" in ks
        assert "c" not in ks

    def test_intersection(self):
        ks1 = KeySet(keys=("a", "b"))
        ks2 = KeySet(keys=("b", "c"))
        inter = ks1.intersection(ks2)
        assert inter.keys == ("b",)

    def test_difference(self):
        ks1 = KeySet(keys=("a", "b"))
        ks2 = KeySet(keys=("b",))
        diff = ks1.difference(ks2)
        assert diff.keys == ("a",)

    def test_union(self):
        ks1 = KeySet(keys=("a",))
        ks2 = KeySet(keys=("b",))
        union = ks1.union(ks2)
        assert set(union.keys) == {"a", "b"}

    def test_as_dict(self):
        ks = KeySet(keys=("a",), source="test", role="out")
        d = ks.as_dict()
        assert d["keys"] == ["a"]
        assert d["source"] == "test"
        assert d["count"] == 1


class TestExtractNodeKeys:
    def test_output_keys_from_dict(self):
        evidence = {
            "metrics": [{"key": "out1"}],
            "documents": [("doc.json", {"a": 1})],
        }
        ks = extract_node_output_keys(evidence)
        assert "out1" in ks.keys
        assert "a" in ks.keys

    def test_input_keys_from_dict(self):
        node = {
            "inputs": [{"key": "in1"}],
            "dependencies": [{"key": "in2"}],
        }
        ks = extract_node_input_keys(node)
        assert "in1" in ks.keys
        assert "in2" in ks.keys

    def test_all_node_keys(self):
        evidence = {"metrics": [{"key": "out1"}]}
        node = {"inputs": [{"key": "in1"}]}
        out, inp = extract_all_node_keys(evidence, node)
        assert "out1" in out.keys
        assert "in1" in inp.keys


# ===================================================================
# graph.py tests
# ===================================================================

class TestBuildGraph:
    def test_from_plan(self):
        plan = {
            "id": "p1",
            "nodes": [{"id": "n1", "output_keys": ["k1"], "input_keys": []}],
            "edges": [{"source": "n1", "target": "n2", "keys": ["k1"]}],
        }
        graph = build_graph_from_plan(plan)
        assert "n1" in graph.nodes
        assert len(graph.edges) == 1

    def test_from_nodes_and_edges(self):
        nodes = [{"id": "n1", "output_keys": ["k1"]}]
        edges = [{"source": "n1", "target": "n2", "keys": ["k1"]}]
        graph = build_graph_from_nodes_and_edges(nodes, edges)
        assert "n1" in graph.nodes
        assert len(graph.edges) == 1


class TestDependencyGraph:
    def test_add_node(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1"))
        assert "n1" in graph.nodes

    def test_add_edge(self):
        graph = DependencyGraph()
        graph.add_edge(Edge(source="n1", target="n2"))
        assert len(graph.edges) == 1

    def test_has_path(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1"))
        graph.add_node(NodeInfo(node_id="n2"))
        graph.add_edge(Edge(source="n1", target="n2"))
        assert graph.has_path("n1", "n2")
        assert not graph.has_path("n2", "n1")

    def test_is_parallel(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1"))
        graph.add_node(NodeInfo(node_id="n2"))
        assert graph.is_parallel("n1", "n2")

    def test_get_upstream_keys(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1", output_keys=["k1"]))
        graph.add_node(NodeInfo(node_id="n2"))
        graph.add_edge(Edge(source="n1", target="n2", keys=["k1"]))
        assert "k1" in graph.get_upstream_keys("n2")

    def test_get_downstream_keys(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1"))
        graph.add_node(NodeInfo(node_id="n2", input_keys=["k1"]))
        graph.add_edge(Edge(source="n1", target="n2", keys=["k1"]))
        assert "k1" in graph.get_downstream_keys("n1")


# ===================================================================
# detect.py tests
# ===================================================================

class TestDetectDependencies:
    def test_consistent(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1", output_keys=["k1"]))
        graph.add_node(NodeInfo(node_id="n2", input_keys=["k1"]))
        graph.add_edge(Edge(source="n1", target="n2", keys=["k1"]))
        result = detect_dependencies(graph)
        assert result.state == DependencyState.CONSISTENT

    def test_parallel_loss(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1", output_keys=["k1"]))
        graph.add_node(NodeInfo(node_id="n2", input_keys=["k1"]))
        # No edge declared
        result = detect_dependencies(graph)
        assert result.state == DependencyState.PARALLEL_LOSS
        assert len(result.parallel_loss_pairs) == 1

    def test_missing_edge(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1", output_keys=["k1"]))
        graph.add_node(NodeInfo(node_id="n2", input_keys=["k2"]))
        # No edge declared, n2 needs k2 but no one produces it
        result = detect_dependencies(graph)
        assert result.state == DependencyState.MISSING_EDGE

    def test_orphan_output(self):
        graph = DependencyGraph()
        graph.add_node(NodeInfo(node_id="n1", output_keys=["k1", "k2"]))
        graph.add_node(NodeInfo(node_id="n2", input_keys=["k2"]))
        graph.add_edge(Edge(source="n1", target="n2", keys=["k2"]))
        result = detect_dependencies(graph)
        assert result.state == DependencyState.ORPHAN_OUTPUT
        assert len(result.orphan_outputs) == 1


class TestDetectPlanDependencies:
    def test_plan_9236_parallel_loss(self):
        plan = get_mock_plan("9236")
        result = detect_plan_dependencies(plan, "9236")
        assert result.state == DependencyState.PARALLEL_LOSS
        assert len(result.parallel_loss_pairs) >= 1

    def test_plan_consistent(self):
        plan = get_mock_plan("consistent_plan")
        result = detect_plan_dependencies(plan, "consistent_plan")
        assert result.state == DependencyState.CONSISTENT

    def test_plan_missing_edge(self):
        plan = get_mock_plan("missing_edge_plan")
        result = detect_plan_dependencies(plan, "missing_edge_plan")
        assert result.state == DependencyState.MISSING_EDGE

    def test_plan_orphan_output(self):
        plan = get_mock_plan("orphan_output_plan")
        result = detect_plan_dependencies(plan, "orphan_output_plan")
        assert result.state == DependencyState.ORPHAN_OUTPUT


class TestDetectAllPlanDependencies:
    def test_multiple_plans(self):
        plans = [get_mock_plan("9236"), get_mock_plan("consistent_plan")]
        results = detect_all_plan_dependencies(plans)
        assert len(results) == 2

    def test_summary_all_states(self):
        plans = generate_mock_plans(10)
        results = detect_all_plan_dependencies(plans)
        summary = compute_summary(results)
        assert summary["total"] == 10
        assert summary["CONSISTENT"] == 3
        assert summary["PARALLEL_LOSS"] == 3
        assert summary["MISSING_EDGE"] == 2
        assert summary["ORPHAN_OUTPUT"] == 2


class TestComputeSummary:
    def test_summary_counts(self):
        results = [
            DetectionResult(plan_id="p1", state=DependencyState.CONSISTENT),
            DetectionResult(plan_id="p2", state=DependencyState.PARALLEL_LOSS),
        ]
        summary = compute_summary(results)
        assert summary["CONSISTENT"] == 1
        assert summary["PARALLEL_LOSS"] == 1
        assert summary["total"] == 2


# ===================================================================
# replay.py tests
# ===================================================================

class TestReplayPair:
    def test_no_runner(self):
        result = replay_pair({}, {}, ())
        assert result.verdict_flipped is False

    def test_with_runner(self):
        def runner(art):
            return "PASS"
        result = replay_pair(
            {"k1": 1.0},
            {"k1": 0.5, "verdict": "PASS"},
            ("k1",),
            runner,
        )
        assert result.verdict_flipped is False
        assert len(result.numerical_changes) == 1

    def test_verdict_flip(self):
        def runner(art):
            return "FAIL"
        result = replay_pair(
            {"k1": 1.0},
            {"k1": 0.5, "verdict": "PASS"},
            ("k1",),
            runner,
        )
        assert result.verdict_flipped is True


class TestExtractValuesFromArtifact:
    def test_simple(self):
        art = {"a": 1, "b": 2}
        vals = extract_values_from_artifact(art, ("a", "b"))
        assert vals == {"a": 1, "b": 2}

    def test_missing_key(self):
        art = {"a": 1}
        vals = extract_values_from_artifact(art, ("a", "b"))
        assert vals == {"a": 1}


class TestGetNestedValue:
    def test_flat(self):
        assert get_nested_value({"a": 1}, "a") == 1

    def test_nested(self):
        assert get_nested_value({"x": {"y": 2}}, "x.y") == 2

    def test_array(self):
        assert get_nested_value({"a": [1, 2]}, "a[0]") == 1

    def test_missing(self):
        assert get_nested_value({"a": 1}, "b") is None


class TestParseKeyPath:
    def test_simple(self):
        assert _parse_key_path("a.b.c") == ["a", "b", "c"]

    def test_array(self):
        assert _parse_key_path("a[0].b") == ["a", "0", "b"]


class TestMergeArtifacts:
    def test_merge(self):
        base = {"a": 1, "b": {"c": 2}}
        updates = {"b.c": 3}
        merged = merge_artifacts(base, updates)
        assert merged["b"]["c"] == 3
        assert base["b"]["c"] == 2  # Original unchanged


class TestSetNestedValue:
    def test_set_flat(self):
        obj = {"a": 1}
        set_nested_value(obj, "a", 2)
        assert obj["a"] == 2

    def test_set_nested(self):
        obj = {"a": {"b": 1}}
        set_nested_value(obj, "a.b", 2)
        assert obj["a"]["b"] == 2


# ===================================================================
# CLI helpers tests
# ===================================================================

class TestCliHelpers:
    def test_get_mock_plan_9236(self):
        plan = get_mock_plan("9236")
        assert plan["id"] == "9236"
        assert len(plan["nodes"]) == 3

    def test_get_mock_plan_other(self):
        plan = get_mock_plan("other")
        assert plan["id"] == "other"

    def test_load_plan_from_file(self, tmp_path):
        plan_file = tmp_path / "plan.json"
        plan_file.write_text(json.dumps({"id": "test", "nodes": [], "edges": []}))
        plan = load_plan(plan_file=str(plan_file))
        assert plan["id"] == "test"

    def test_load_plan_from_id(self):
        plan = load_plan(plan_id="9236")
        assert plan["id"] == "9236"

    def test_generate_mock_plans(self):
        plans = generate_mock_plans(10)
        assert len(plans) == 10
        states = [p["id"] for p in plans]
        assert "consistent_plan" in states
        assert "9236" in states
        assert "missing_edge_plan" in states
        assert "orphan_output_plan" in states

    def test_determinism(self):
        plan = get_mock_plan("9236")
        r1 = detect_plan_dependencies(plan, "9236")
        r2 = detect_plan_dependencies(plan, "9236")
        assert r1.as_dict() == r2.as_dict()

    def test_performance(self):
        plans = generate_mock_plans(10)
        start = time.time()
        detect_all_plan_dependencies(plans)
        elapsed = time.time() - start
        assert elapsed < 5.0  # P6: ≤5s per plan (batch of 10)
