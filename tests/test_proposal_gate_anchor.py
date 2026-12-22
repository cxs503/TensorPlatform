"""测试锚点新鲜度门。"""

import pytest
from unittest.mock import MagicMock
from tools.proposal_gate.config import GateConfig
from tools.proposal_gate.anchor import AnchorFreshnessGate, AnchorCheckResult


def _make_cfg(extra: dict | None = None) -> GateConfig:
    base = {
        "repo_whitelist": ["TensorPlatform"],
        "dedup": {"shingle_size": 3, "dup_threshold": 0.85, "twin_dependency_overlap": 0.8, "review_threshold": 0.55},
        "contract": {"min_criteria": 3, "numeric_pattern": r"\d+", "states": {"accepted": "proposal"}},
        "ledger": {"table": "test_ledger"},
        "states": {"accepted": "proposal"},
        "anchor": {
            "slug_patterns": [r"\b([A-Z]+-[A-Z]+-[A-Z0-9-]+)\b"],
            "stale_states": ["done", "verified"],
        }
    }
    if extra:
        base.update(extra)
    return GateConfig.from_dict(base)


class TestAnchorFreshnessGate:
    def test_extract_slugs(self):
        cfg = _make_cfg()
        ledger = MagicMock()
        ledger.find_by_slug = MagicMock(return_value=None)
        gate = AnchorFreshnessGate(cfg, ledger)
        text = "Anchor GAP-DEM-AUTOCALIB is referenced"
        slugs = gate.extract_slugs(text)
        assert "GAP-DEM-AUTOCALIB" in slugs

    def test_check_fresh(self):
        cfg = _make_cfg()
        ledger = MagicMock()
        ledger.find_by_slug = MagicMock(return_value=None)
        gate = AnchorFreshnessGate(cfg, ledger)
        result = gate.check("GAP-DEM-AUTOCALIB")
        assert result.is_fresh is True
        assert result.state is None

    def test_check_stale(self):
        cfg = _make_cfg()
        mock_row = MagicMock()
        mock_row.state = "done"
        ledger = MagicMock()
        ledger.find_by_slug = MagicMock(return_value=mock_row)
        gate = AnchorFreshnessGate(cfg, ledger)
        result = gate.check("GAP-DEM-AUTOCALIB")
        assert result.is_fresh is False
        assert result.state == "done"
        assert "stale" in result.reasons[0].lower()

    def test_check_all(self):
        cfg = _make_cfg()
        ledger = MagicMock()
        ledger.find_by_slug = MagicMock(return_value=None)
        gate = AnchorFreshnessGate(cfg, ledger)
        text = "Check GAP-DEM-AUTOCALIB and GAP-FEM-ELASTOPLASTIC"
        results = gate.check_all(text)
        assert len(results) == 2
        assert all(r.is_fresh for r in results)

    def test_has_stale_anchor(self):
        cfg = _make_cfg()
        mock_row = MagicMock()
        mock_row.state = "verified"
        ledger = MagicMock()
        ledger.find_by_slug = MagicMock(return_value=mock_row)
        gate = AnchorFreshnessGate(cfg, ledger)
        text = "Anchor GAP-FEM-ELASTOPLASTIC is done"
        is_stale, results = gate.has_stale_anchor(text)
        assert is_stale is True
        assert any(not r.is_fresh for r in results)

    def test_no_slugs(self):
        cfg = _make_cfg()
        ledger = MagicMock()
        ledger.find_by_slug = MagicMock(return_value=None)
        gate = AnchorFreshnessGate(cfg, ledger)
        text = "No anchors here"
        is_stale, results = gate.has_stale_anchor(text)
        assert is_stale is False
        assert len(results) == 1
        assert results[0].slug == ""
