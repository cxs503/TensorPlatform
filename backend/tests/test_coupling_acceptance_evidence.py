"""Regression tests for the real m7212 acceptance runner (no solver claims)."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "contracts" / "coupling"


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "coupling_r90_" + name, ROOT / "tools" / "coupling_contracts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def acceptance():
    return _load("acceptance")


def test_complete_preflight(acceptance):
    ids = ["solver.resistance", "solver.seakeeping", "solver.propulsion"]
    assert acceptance._versioning_input_errors(ids, ids, ids, ids) == []


def test_missing_contracts_are_reported(acceptance):
    ids = ["solver.resistance", "solver.seakeeping", "solver.propulsion"]
    reduced = ["solver.resistance", "solver.propulsion"]
    assert acceptance._versioning_input_errors(reduced, reduced, ids, ids) == [
        {"code": "MISSING_CONTRACT", "layer": "v1", "contract_id": "solver.seakeeping"},
        {"code": "MISSING_CONTRACT", "layer": "v2", "contract_id": "solver.seakeeping"},
    ]


def test_duplicate_contract_is_reported(acceptance):
    assert acceptance._versioning_input_errors(["a", "a"], ["a"], ["a"], ["a"]) == [
        {"code": "DUPLICATE_CONTRACT_ID", "layer": "v1"}]


def test_missing_execution_payload_is_reported(acceptance):
    assert acceptance._versioning_input_errors(["a"], ["a"], ["a"], []) == [
        {"code": "MISSING_EXECUTION_PAYLOAD", "contract_id": "a"}]


def test_missing_migration_is_reported(acceptance):
    errors = acceptance._versioning_input_errors(["a", "b"], ["a", "b"], ["a"], ["a", "b"])
    assert errors == [{"code": "MISSING_MIGRATION", "contract_id": "b"}]


def test_empty_registry_cannot_pass(acceptance):
    assert acceptance._versioning_input_errors([], [], [], []) == [
        {"code": "EMPTY_MIGRATION_REGISTRY"}]


def test_real_registry_removal_reports_failure(acceptance, tmp_path):
    data = tmp_path / "coupling"
    shutil.copytree(DATA, data)
    (data / "v1" / "resistance.json").unlink()
    result = acceptance.criterion_d(data)
    assert result["pass"] is False
    assert result["all_migrations_executable"] is False
    assert {"code": "MISSING_CONTRACT", "layer": "v1",
            "contract_id": "solver.resistance"} in result["input_errors"]
    assert result["contracts"] == []


def test_real_registry_parse_failure_is_retained(acceptance, tmp_path):
    data = tmp_path / "coupling"
    shutil.copytree(DATA, data)
    (data / "v1" / "bad.json").write_text("{", encoding="utf-8")
    result = acceptance.criterion_d(data)
    assert result["pass"] is False
    assert any(e["code"] == "REGISTRY_PARSE_ERROR" and e["layer"] == "v1"
               for e in result["input_errors"])


def test_real_empty_migrations_are_not_vacuous_success(acceptance, tmp_path):
    data = tmp_path / "coupling"
    shutil.copytree(DATA, data)
    (data / "migrations.v1_to_v2.json").write_text(
        json.dumps({"contracts": {}}), encoding="utf-8")
    result = acceptance.criterion_d(data)
    assert result["pass"] is False
    assert {"code": "EMPTY_MIGRATION_REGISTRY"} in result["input_errors"]


@pytest.mark.parametrize("evidence", [
    {},
    {"all_pass": False, "gates": {"d": False}},
    {"all_pass": True, "gates": {}},
    {"all_pass": True, "gates": {
        "a": True, "b": True, "c": True, "d": False, "e": True, "positive_control": True}},
    {"all_pass": True, "gates": {
        "a": True, "b": True, "c": True, "d": 1, "e": True, "positive_control": True}},
])
def test_failed_evidence_cannot_render_passing_report(evidence):
    with pytest.raises(ValueError, match="incomplete or failed evidence"):
        _load("report").build(evidence)


def test_migration_reader_preserves_real_registry(acceptance):
    path = DATA / "migrations.v1_to_v2.json"
    actual, errors = acceptance._load_migration_registry(path)
    assert not errors
    assert actual == json.loads(path.read_text(encoding="utf-8"))["contracts"]
    assert len(actual) == 3


@pytest.mark.parametrize("raw,code", [
    ('{', "MIGRATION_REGISTRY_PARSE_ERROR"),
    ('{"contracts": {}, "contracts": {}}', "MIGRATION_REGISTRY_PARSE_ERROR"),
    ('{"contracts": {"solver.resistance": {}, "solver.resistance": {}}}',
     "MIGRATION_REGISTRY_PARSE_ERROR"),
    ('{"contracts": {"a": {"migrations": [{"kind": "rename", "kind": "unit_rescale"}]}}}',
     "MIGRATION_REGISTRY_PARSE_ERROR"),
    ('[]', "MIGRATION_REGISTRY_SHAPE_ERROR"),
    ('{"contracts": []}', "MIGRATION_REGISTRY_SHAPE_ERROR"),
    ('{"contracts": {"a": null}}', "MIGRATION_ENTRY_SHAPE_ERROR"),
    ('{"contracts": {"a": {"migrations": [false]}}}', "MIGRATION_ENTRY_SHAPE_ERROR"),
    ('{"contracts": {"a": {}}}', "MIGRATION_ENTRY_SHAPE_ERROR"),
])
def test_malformed_migration_evidence_is_retained(acceptance, tmp_path, raw, code):
    data = tmp_path / "coupling"
    shutil.copytree(DATA, data)
    path = data / "migrations.v1_to_v2.json"
    path.write_text(raw, encoding="utf-8")
    actual, errors = acceptance._load_migration_registry(path)
    assert actual == {}
    assert errors[0]["code"] == code
    result = acceptance.criterion_d(data)
    assert result["pass"] is False
    assert result["contracts"] == []
    assert any(error["code"] == code for error in result["input_errors"])


def test_missing_migration_file_is_reported(acceptance, tmp_path):
    data = tmp_path / "coupling"
    shutil.copytree(DATA, data)
    (data / "migrations.v1_to_v2.json").unlink()
    result = acceptance.criterion_d(data)
    assert result["pass"] is False
    assert any(e["code"] == "MIGRATION_REGISTRY_PARSE_ERROR"
               for e in result["input_errors"])


@pytest.mark.parametrize("field,bad", [
    ("old_version", None), ("old_version", True), ("old_version", 1.0),
    ("old_version", "1"), ("old_version", 2), ("new_version", None),
    ("new_version", 3), ("new_version", 2.0), ("new_version", "2"),
])
def test_migration_declaration_is_bound_to_v1_v2(acceptance, tmp_path, field, bad):
    data = tmp_path / "coupling"
    shutil.copytree(DATA, data)
    path = data / "migrations.v1_to_v2.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    entry = raw["contracts"]["solver.resistance"]
    if bad is None:
        del entry[field]
    else:
        entry[field] = bad
    path.write_text(json.dumps(raw), encoding="utf-8")
    registry, errors = acceptance._load_migration_registry(path)
    expected = {"code": "MIGRATION_VERSION_DECLARATION_ERROR",
                "contract_id": "solver.resistance"}
    assert registry == {}
    assert errors == [expected]
    result = acceptance.criterion_d(data)
    assert result["pass"] is False
    assert result["contracts"] == []
    assert expected in result["input_errors"]
