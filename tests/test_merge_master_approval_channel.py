"""Test recorded policy classification without contacting production."""
import pytest

from tools.merge_master.approval_channel import approval_channel


@pytest.mark.parametrize("note, expected", [
    ("[auto-approve] TP_AUTO_APPROVE_DEV_ACCEPTANCE: 交付验收自动批准", "blanket_auto_approval"),
    ("  [AUTO-APPROVE]  TP_AUTO_APPROVE_DEV_ACCEPTANCE: approved", "blanket_auto_approval"),
    ("[auto-approve] OTHER_POLICY: reviewed", "other_auto_approval_unverified"),
    ("reviewer cites [auto-approve] TP_AUTO_APPROVE_DEV_ACCEPTANCE: historical", "unverified"),
    ("reviewed", "unverified"),
    ("", "unknown"),
    (None, "unknown"),
    (True, "unknown"),
])
def test_approval_channel(note, expected):
    assert approval_channel(note) == expected
