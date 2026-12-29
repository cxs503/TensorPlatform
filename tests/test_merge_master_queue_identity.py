"""Pure identity contract regressions; no network or mocked providers."""
from tools.merge_master.queue_identity import canonical_queue_inputs


def test_configured_spelling_and_order_are_preserved():
    assert canonical_queue_inputs(
        ['TensorPlatform', 'tensorplatform', 'TensorPhysics', 'TENSORPLATFORM'], []
    ) == (['TensorPlatform', 'TensorPhysics'], [])


def test_supplement_uses_same_identity_as_configured_repo():
    assert canonical_queue_inputs(['TensorPlatform'], [
        ('tensorplatform', 1704), ('TENSORPLATFORM', '1704'),
        ('TensorPlatform', 1705),
    ]) == (['TensorPlatform'], [('TensorPlatform', 1704), ('TensorPlatform', 1705)])


def test_unconfigured_supplement_remains_available_once():
    assert canonical_queue_inputs(['TensorPlatform'], [
        ('TensorPhysics', 811), ('tensorphysics', 811), ('TENSORPHYSICS', 812),
    ]) == (['TensorPlatform'], [('TensorPhysics', 811), ('TensorPhysics', 812)])


def test_equal_pr_numbers_in_distinct_repos_are_not_collapsed():
    assert canonical_queue_inputs(['TensorPlatform', 'TensorPhysics'], [
        ('tensorplatform', 41), ('tensorphysics', 41),
    ]) == (['TensorPlatform', 'TensorPhysics'], [('TensorPlatform', 41), ('TensorPhysics', 41)])


def test_empty_inputs():
    assert canonical_queue_inputs([], None) == ([], [])


def test_iterables_and_repeated_extra_only_names():
    assert canonical_queue_inputs(iter(['TensorPlatform']), iter([
        ('TensorShip', 41), ('tensorship', '41'),
    ])) == (['TensorPlatform'], [('TensorShip', 41)])
