"""
Base class for all probes.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional
import time


@dataclass
class ProbeResult:
    """Result of a probe execution."""
    name: str
    passed: bool
    severity: str  # 'P0', 'P1', 'P2'
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "severity": self.severity,
            "message": self.message,
            "details": self.details,
            "timestamp": self.timestamp
        }


class ProbeBase(ABC):
    """Abstract base class for all probes."""

    def __init__(self, name: str, severity: str = "P1"):
        self.name = name
        self.severity = severity

    @abstractmethod
    def execute(self) -> ProbeResult:
        """Execute the probe and return the result."""
        pass

    def __repr__(self):
        return f"Probe(name={self.name}, severity={self.severity})"
