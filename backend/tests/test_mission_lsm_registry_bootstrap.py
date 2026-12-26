"""Tooling-only regression: actual pytest subprocess, no mocked provider."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.m34564 import gen_platform_registry as producer


@pytest.mark.parametrize("body,expected", [
    ("def test_producer():\n    assert True\n", (True, 1)),
    ("def test_producer():\n    assert False\n", (False, 0)),
    ("import pytest\n@pytest.mark.skip\ndef test_producer():\n    pass\n", (False, 0)),
    ("import pytest\n@pytest.mark.xfail\ndef test_producer():\n    assert False\n", (False, 0)),
    ("import pytest\n@pytest.mark.xfail\ndef test_producer():\n    assert True\n", (False, 0)),
    ("", (False, 0)),
])
def test_producer_subprocess_never_counts_consumer_or_nonpassing_run(tmp_path, monkeypatch, body, expected):
    path = tmp_path / "backend/tests/test_mission_lsm_formal.py"
    path.parent.mkdir(parents=True)
    path.write_text(body + "\ndef test_c7_capability_bit_is_real_and_consistent():\n    assert False\n",
                    encoding="utf-8")
    # Reproduce the actual repo's quiet config; report must not depend on terminal text.
    (tmp_path / "pytest.ini").write_text("[pytest]\naddopts = -qq\n", encoding="utf-8")
    monkeypatch.setattr(producer, "REPO_ROOT", tmp_path)
    assert producer._pytest_green() == expected
