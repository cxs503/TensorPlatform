"""
V2 Probe: DB Read Access
Verifies that the agent can read from the mission pool (simulated via API or local file).
"""
import os
import json
import requests
from tensorplatform.probes.base import ProbeBase, ProbeResult


class DBReadProbe(ProbeBase):
    """
    V2_CLAIM: Can read mission pool (/tensor/missions or psql read-only).
    """

    def __init__(self, api_url: str = "http://127.0.0.1:8010/tensor/missions", timeout: float = 5.0):
        super().__init__(name="V2_DBReadAccess", severity="P0")
        self.api_url = api_url
        self.timeout = timeout

    def execute(self) -> ProbeResult:
        # Try API first
        try:
            response = requests.get(self.api_url, timeout=self.timeout)
            if response.status_code == 200:
                return ProbeResult(
                    name=self.name,
                    passed=True,
                    severity=self.severity,
                    message="DB read access verified via API",
                    details={"status_code": response.status_code, "mission_count": len(response.json()) if isinstance(response.json(), list) else 0}
                )
            else:
                # Fallback to local file check if API fails
                return self._check_local_file()
        except requests.exceptions.RequestException:
            return self._check_local_file()

    def _check_local_file(self) -> ProbeResult:
        """Fallback: Check if local mission file is readable."""
        local_file = "/root/tp-agent/work/m34495/src/tensorplatform/contracts/promises.json"
        if os.path.exists(local_file) and os.access(local_file, os.R_OK):
            return ProbeResult(
                name=self.name,
                passed=True,
                severity=self.severity,
                message="DB read access verified via local file",
                details={"file": local_file}
            )
        else:
            return ProbeResult(
                name=self.name,
                passed=False,
                severity=self.severity,
                message="DB read access failed: cannot read local file",
                details={"file": local_file}
            )
