import pytest

from tools.audit.audit_rollback_history import EXPECTED, FORWARD, ROLLBACK, assess


def healthy(**changes):
    inputs = dict(ledger_present=True, versions={FORWARD},
                  relations={name: kinds[0] for name, kinds in EXPECTED.items()},
                  trigger_enabled=True, role_present=True)
    inputs.update(changes)
    return assess(**inputs)


def test_structure_is_not_data_integrity():
    result = healthy()
    assert result["status"] == "STRUCTURE_PRESENT"
    assert result["historical_data_integrity"] == "NOT_VERIFIED"
    assert result["permissions_and_trigger_behavior"] == "NOT_VERIFIED"


@pytest.mark.parametrize("changes,reason", [
    ({"ledger_present": False, "versions": set()}, "migration_ledger_missing"),
    ({"versions": set()}, "forward_record_missing"),
    ({"versions": {FORWARD, ROLLBACK}}, "historical_rollback_record_present"),
    ({"relations": {}}, "audit_relations_missing_or_wrong_kind"),
    ({"relations": {name: "v" for name in EXPECTED}}, "audit_relations_missing_or_wrong_kind"),
    ({"trigger_enabled": False}, "append_only_trigger_missing_or_disabled"),
    ({"role_present": False}, "audit_reader_role_missing"),
])
def test_incomplete_structure_requires_review(changes, reason):
    result = healthy(**changes)
    assert result["status"] == "REVIEW_REQUIRED"
    assert reason in result["reasons"]
