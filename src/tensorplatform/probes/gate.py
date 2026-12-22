"""
Fail-Closed Gate
Runs all probes and fails (non-zero exit) if P0 violations occur.
"""
import json
import os
import sys
from typing import List
from tensorplatform.probes.base import ProbeBase, ProbeResult


class FailClosedGate:
    """
    Fail-Closed Gate: Runs probes and fails if P0 violations occur.
    """

    def __init__(self, probes: List[ProbeBase], violations_file: str = "violations.json"):
        self.probes = probes
        self.violations_file = violations_file
        self.results: List[ProbeResult] = []

    def run(self) -> bool:
        """
        Run all probes. Returns True if all pass, False otherwise.
        """
        self.results = []
        for probe in self.probes:
            result = probe.execute()
            self.results.append(result)
            print(f"[{result.severity}] {result.name}: {'PASS' if result.passed else 'FAIL'} - {result.message}")

        # Check for P0 violations
        p0_violations = [r for r in self.results if not r.passed and r.severity == "P0"]
        
        if p0_violations:
            self._save_violations(p0_violations)
            return False
        return True

    def _save_violations(self, violations: List[ProbeResult]):
        """Save violations to a JSON file."""
        violations_data = {
            "timestamp": violations[0].timestamp if violations else None,
            "violations": [v.to_dict() for v in violations]
        }
        
        # Save to current directory or specified path
        output_path = self.violations_file
        if not os.path.isabs(output_path):
            output_path = os.path.join(os.getcwd(), output_path)
            
        with open(output_path, 'w') as f:
            json.dump(violations_data, f, indent=2)
        
        print(f"Violations saved to {output_path}")

    def get_results(self) -> List[ProbeResult]:
        """Return all probe results."""
        return self.results
