"""Knowledge Governance — trust gradient, scanner, and exporter.

Provides:
- Trust state machine (production → evidence → reviewed → published)
- OSS/Literature scanner with QR blind calculation
- Epistemic exporter for AI training sets
"""
from .trust_state_machine import TrustStateMachine, TrustState, TrustTransitionError
from .scanner import KnowledgeScanner, QRBlindVerifier
from .exporter import EpistemicExporter

__all__ = [
    "TrustStateMachine",
    "TrustState",
    "TrustTransitionError",
    "KnowledgeScanner",
    "QRBlindVerifier",
    "EpistemicExporter",
]
