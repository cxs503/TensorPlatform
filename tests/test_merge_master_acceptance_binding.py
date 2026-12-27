import pytest

from tools.merge_master.acceptance_binding import acceptance_binding_problems

BASE = "a" * 40
HEAD = "b" * 40
OTHER = "c" * 40


def check(base=BASE, head=HEAD, approved_base=BASE, approved_head=HEAD):
    return acceptance_binding_problems(current_base_sha=base, current_head_sha=head,
                                       approved_base_sha=approved_base,
                                       approved_head_sha=approved_head)


def test_exact_pair():
    assert check() == ()


def test_old_acceptance_without_pins():
    assert check(approved_base=None, approved_head=None) == (
        "approved_base_sha_missing", "approved_head_sha_missing")


def test_base_drift():
    assert check(base=OTHER) == ("approved_base_sha_mismatch",)


def test_head_drift():
    assert check(head=OTHER) == ("approved_head_sha_mismatch",)


def test_swapped_pins():
    assert check(approved_base=HEAD, approved_head=BASE) == (
        "approved_base_sha_mismatch", "approved_head_sha_mismatch")


@pytest.mark.parametrize("bad", [True, 42, {}, [], "a" * 39, "a" * 41, "G" * 40,
                                 "a" * 40 + "\n", "0" * 40, "A" * 40])
def test_invalid_approved_pin(bad):
    assert check(approved_head=bad) == ("approved_head_sha_invalid",)


@pytest.mark.parametrize("bad", [None, "", "0" * 40, "a" * 7, False])
def test_invalid_current_pin(bad):
    assert check(base=bad) == ("current_base_sha_invalid",)


def test_no_pin_inference_from_current_sha():
    assert acceptance_binding_problems(current_base_sha=BASE, current_head_sha=HEAD) == (
        "approved_base_sha_missing", "approved_head_sha_missing")
