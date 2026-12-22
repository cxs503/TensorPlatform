"""测试物理三元组抽取与对齐。"""

import pytest
from tools.proposal_gate.config import GateConfig
from tools.proposal_gate.triplet import PhysicalTriplet, TripletExtractor, align_triplets, novelty_score_from_alignment


def _make_cfg(extra: dict | None = None) -> GateConfig:
    base = {
        "repo_whitelist": ["TensorPlatform"],
        "dedup": {"shingle_size": 3, "dup_threshold": 0.85, "twin_dependency_overlap": 0.8, "review_threshold": 0.55},
        "contract": {"min_criteria": 3, "numeric_pattern": r"\d+", "states": {"accepted": "proposal"}},
        "ledger": {"table": "test_ledger"},
        "states": {"accepted": "proposal"},
        "triplet": {
            "patterns": {
                "quantity": r"(resistance|thrust|sinkage)",
                "criterion": r"(error|convergence|conservation)",
                "condition": r"(Froude|ice|steady)",
            },
            "slot_vocab": {
                "quantity": ["resistance", "thrust"],
                "criterion": ["error", "convergence"],
                "condition": ["Froude", "ice"],
            }
        }
    }
    if extra:
        base.update(extra)
    return GateConfig.from_dict(base)


class TestPhysicalTriplet:
    def test_slot_key_normalization(self):
        t = PhysicalTriplet(quantity="resistance", criterion="error < 5%", condition="Froude=0.28")
        assert t.slot_key() == "resistance|error < 5%|froude=0.28"

    def test_as_dict(self):
        t = PhysicalTriplet(quantity="thrust", criterion="convergence", condition="steady", confidence=0.9)
        d = t.as_dict()
        assert d["quantity"] == "thrust"
        assert d["criterion"] == "convergence"
        assert d["condition"] == "steady"
        assert d["confidence"] == 0.9


class TestTripletExtractor:
    def test_extract_basic(self):
        cfg = _make_cfg()
        extractor = TripletExtractor(cfg)
        text = "Calculate resistance error at Froude=0.28"
        triplets = extractor.extract(text)
        assert len(triplets) > 0
        assert any(t.quantity == "resistance" for t in triplets)
        assert any(t.criterion == "error" for t in triplets)
        assert any(t.condition == "Froude" for t in triplets)

    def test_extract_empty(self):
        cfg = _make_cfg()
        extractor = TripletExtractor(cfg)
        triplets = extractor.extract("")
        assert triplets == []

    def test_extract_no_match(self):
        cfg = _make_cfg()
        extractor = TripletExtractor(cfg)
        triplets = extractor.extract("random text without keywords")
        # Should return empty or unknown triplets
        assert len(triplets) == 0 or all(t.quantity == "unknown" for t in triplets)


class TestAlignTriplets:
    def test_greedy_alignment(self):
        proposed = [
            PhysicalTriplet("resistance", "error", "Froude"),
            PhysicalTriplet("thrust", "convergence", "ice"),
        ]
        existing = [
            PhysicalTriplet("resistance", "error", "Froude"),
            PhysicalTriplet("drag", "balance", "steady"),
        ]
        score, matches = align_triplets(proposed, existing, method="greedy")
        assert score < 1.0  # Not fully novel
        assert len(matches) == 2
        # First should match
        assert matches[0][0].slot_key() == matches[0][1].slot_key()

    def test_full_novelty(self):
        proposed = [PhysicalTriplet("new_qty", "new_crit", "new_cond")]
        existing = [PhysicalTriplet("old_qty", "old_crit", "old_cond")]
        score, _ = align_triplets(proposed, existing)
        assert score == 1.0  # Fully novel

    def test_full_duplicate(self):
        t = PhysicalTriplet("same", "same", "same")
        proposed = [t]
        existing = [t]
        score, _ = align_triplets(proposed, existing)
        assert score == 0.0  # No novelty

    def test_novelty_score_from_alignment(self):
        proposed = [PhysicalTriplet("a", "b", "c")]
        existing = [PhysicalTriplet("a", "b", "c")]
        assert novelty_score_from_alignment(proposed, existing) == 0.0
