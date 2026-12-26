"""Verify the packaged declarations against the actual consumer interfaces."""
import pytest

from api.core.domain_bindings import bind_declared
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
