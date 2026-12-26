"""Receipt identity regressions; pure production functions, no fake providers."""
import pytest
from tools.merge_master.merge_receipt import matching_receipt, prior_execution_matches


@pytest.mark.parametrize('size', [40, 64])
@pytest.mark.parametrize('field', ['head', 'merge'])
def test_zero_object_id_is_not_a_receipt(size, field):
    head, merge = 'a' * size, 'b' * size
    if field == 'head':
        head = '0' * size
    else:
        merge = '0' * size
    record = {'sha': head, 'merge_commit': merge, 'mission_id': 42}
    assert not matching_receipt(record, head_sha=head, merge_sha=merge, mission_id=42)


@pytest.mark.parametrize('reasons', [None, {}, 'not a list', 1, [False]])
def test_invalid_decision_reasons_are_not_execution_evidence(reasons):
    head, merge = 'a' * 40, 'b' * 40
    record = {'action': 'MERGE', 'sha': head, 'merge_commit': merge,
              'mission_id': 42, 'reasons': reasons}
    assert not prior_execution_matches(record, head_sha=head, merge_sha=merge, mission_id=42)


@pytest.mark.parametrize('reasons,expected', [([], True), (['dry_run_eligible'], False)])
def test_valid_decision_and_plan_distinguished(reasons, expected):
    head, merge = 'a' * 40, 'b' * 40
    record = {'action': 'MERGE', 'sha': head, 'merge_commit': merge,
              'mission_id': 42, 'reasons': reasons}
    assert prior_execution_matches(record, head_sha=head, merge_sha=merge, mission_id=42) is expected
