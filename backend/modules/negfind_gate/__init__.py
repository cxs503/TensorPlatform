"""
Negative Findings Registration & Duplicate Attempt Gate
=======================================================
Mechanism: Register negated hypotheses as retrievable facts and gate
proposals/nodes against duplicate attempts.

Components:
- negfind_extractor: Extract negative findings from mission results/checks.
- dup_detector: SimHash/MinHash based duplicate detection.
- admission_gate: Gate logic for proposals/nodes.
- historical_replay: Replay historical waves to output duplicate clusters.
"""

from .negfind_extractor import NegativeFindingsExtractor
from .dup_detector import DuplicateDetector
from .admission_gate import AdmissionGate
from .historical_replay import HistoricalReplay

__all__ = [
    "NegativeFindingsExtractor",
    "DuplicateDetector",
    "AdmissionGate",
    "HistoricalReplay",
]
