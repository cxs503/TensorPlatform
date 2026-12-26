"""Verify the packaged declarations against the actual consumer interfaces."""
import json

import pytest

from api.core.domain_bindings import _DECLARATIONS, _declarations, bind_declared
from api.core.domain_provider import (
    DomainNotProvided,
    describe,
    load_registry,
    provide_domain,
    register_domain,
)
from api.domain import contract_sources, mission_state_machine, ship_resistance


@pytest.mark.parametrize(("name", "expected"), [
    ("contracts.violation", contract_sources.ContractViolation),
    ("contracts.events.consumer", contract_sources.EventConsumer),
    ("contracts.events.drift", contract_sources.SchemaDriftError),
    ("contracts.events.load", contract_sources.event_schema_contract),
    ("contracts.registry.checker", contract_sources.RegistryCompletenessChecker),
    ("contracts.registry.load", contract_sources.capability_registry_contract),
    ("contracts.tasks.consumer", contract_sources.TaskVocabularyConsumer),
    ("contracts.tasks.load", contract_sources.task_vocabulary_contract),
    ("mission.transition.check", mission_state_machine.assert_transition),
    ("mission.transition.error", mission_state_machine.InvalidTransition),
    ("benchmark.breakdown", ship_resistance.resistance_breakdown),
    ("benchmark.friction", ship_resistance.ittc57_cf),
])
def test_declared_reference_preserves_identity(name, expected):
    assert bind_declared(name) is expected
    assert provide_domain(name) is expected
    with pytest.raises(DomainNotProvided, match="takes no arguments"):
        provide_domain(name, "unexpected")


def test_binding_rejects_unknown_name():
    with pytest.raises(DomainNotProvided, match="missing or invalid"):
        bind_declared("mission.transition.unknown")


def test_transition_checker_rejects_shadowed_guard():
    name = "mission.transition.check"
    guard = bind_declared(name)
    prior = describe(name)
    try:
        register_domain(name, prior["target"], owner_repo=prior["owner_repo"])
        assert provide_domain(name, "queued", "claimed") is None
        with pytest.raises(DomainNotProvided, match="conflicting registration"):
            bind_declared(name)
    finally:
        load_registry({name: prior})
    assert bind_declared(name) is guard


@pytest.mark.parametrize("version", [True, 1.0, "1", 2])
def test_binding_requires_integer_v1(tmp_path, version):
    doc = json.loads(_DECLARATIONS.read_text(encoding="utf-8"))
    doc["version"] = version
    path = tmp_path / _DECLARATIONS.name
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(DomainNotProvided, match="invalid"):
        _declarations(path)


@pytest.mark.parametrize("level", ["root", "bindings", "entry"])
def test_duplicate_keys_cannot_reassign_guard(tmp_path, level):
    doc = json.loads(_DECLARATIONS.read_text(encoding="utf-8"))
    name = "mission.transition.check"
    original = doc["bindings"][name]
    alternate = doc["bindings"]["mission.transition.error"]
    raw = json.dumps(doc)
    if level == "root":
        raw = '{"version": 2, ' + raw[1:]
    elif level == "bindings":
        raw = raw.replace(f'"{name}":', f'"{name}": {json.dumps(alternate)}, "{name}":')
    else:
        entry = json.dumps(original)
        duplicate = '{"target": ' + json.dumps(alternate["target"]) + ', ' + entry[1:]
        raw = raw.replace(entry, duplicate)
    # A permissive JSON parser would silently hide the first value.
    assert json.loads(raw) == doc and raw != json.dumps(doc)
    path = tmp_path / _DECLARATIONS.name
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(DomainNotProvided, match="duplicate key"):
        _declarations(path)


@pytest.mark.parametrize("scope", ["document", "binding"])
@pytest.mark.parametrize("owner", ["", "   ", " TensorPlatform", "TensorPlatform\t", None])
def test_invalid_owner_fails_closed(tmp_path, scope, owner):
    doc = json.loads(_DECLARATIONS.read_text(encoding="utf-8"))
    target = doc if scope == "document" else doc["bindings"]["mission.transition.check"]
    target["owner_repo"] = owner
    path = tmp_path / _DECLARATIONS.name
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(DomainNotProvided, match="invalid"):
        _declarations(path)


@pytest.mark.parametrize("target", [
    "", " ", None, ":guard", "x:", "x..y:guard", "x:y:z", "x:guard()", " x:y", "x:y ",
])
def test_invalid_binding_target_fails_before_import(tmp_path, target):
    doc = json.loads(_DECLARATIONS.read_text(encoding="utf-8"))
    doc["bindings"]["mission.transition.check"]["target"] = target
    path = tmp_path / _DECLARATIONS.name
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(DomainNotProvided, match="invalid"):
        _declarations(path)
