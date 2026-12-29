import pytest

from tools.merge_master.report_counts import report_counts


@pytest.mark.parametrize("report, expected", [
    ("152 passed, 0 failed, 0 errors", (152, 0, 0)),
    ("8,592 passed, 1,000 failed, 0 errors", (8592, 1000, 0)),
    ("10 passed, 0 failed; 1,000 errors", (10, 0, 1000)),
    ("152 PASSED, 2 FAILED, 1 ERROR", (152, 2, 1)),
    ("152 passed, 0 failed; retry summary: 2 FAILED", (152, 2, None)),
    ("1,234,567 passed, 2,000 failed, 3,000 errors", (1234567, 2000, 3000)),
    ("1 passed; 10 failed; 2 failed", (1, 10, None)),
    ("no summary", (None, None, None)),
    ("", (None, None, None)),
    ("10 passed, 1 error", (10, None, 1)),
])
def test_report_counts(report, expected):
    assert report_counts(report) == expected


def test_prior_summary_parser_regression():
    # Exact old patterns from gates.py; demonstrate the defect on real text.
    import re
    assert int(re.search(r"(\d+)\s+failed", "1,000 failed").group(1)) == 0
    assert int(re.search(r"\b(\d+)\s+errors?\b", "1,000 errors", re.I).group(1)) == 0
    assert report_counts("1,000 failed, 1,000 errors") == (None, 1000, 1000)


@pytest.mark.parametrize("report", ["1,000 failed", "1,000 errors", "2 FAILED"])
def test_gate_rejects_nonzero_summary_despite_green_ci(report):
    from tools.merge_master.gates import gate_tests
    from tools.merge_master.model import MissionRecord

    sha = "a" * 40
    check = {"name": "tests", "head_sha": sha, "status": "completed",
             "conclusion": "success"}
    assert not gate_tests(MissionRecord(checks_text=report), [check], head_sha=sha).ok
    assert gate_tests(MissionRecord(checks_text="152 passed, 0 failed"),
                      [check], head_sha=sha).ok
