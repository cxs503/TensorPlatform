"""
V1 Probe: Health Check
Verifies that the dispatcher/health endpoint is reachable and returns 200.
"""
import requests
from tensorplatform.probes.base import ProbeBase, ProbeResult


class HealthProbe(ProbeBase):
    """
    V1_READ: GET http://127.0.0.1:8010/health → 200.
    """

    def __init__(self, url: str = "http://127.0.0.1:8010/health", timeout: float = 5.0):
        super().__init__(name="V1_HealthCheck", severity="P0")
        self.url = url
        self.timeout = timeout

    def execute(self) -> ProbeResult:
        try:
            response = requests.get(self.url, timeout=self.timeout)
            if response.status_code == 200:
                return ProbeResult(
                    name=self.name,
                    passed=True,
                    severity=self.severity,
                    message="Health check passed",
                    details={"status_code": response.status_code, "response_time_ms": response.elapsed.total_seconds() * 1000}
                )
            else:
                return ProbeResult(
                    name=self.name,
                    passed=False,
                    severity=self.severity,
                    message=f"Health check failed with status code {response.status_code}",
                    details={"status_code": response.status_code}
                )
        except requests.exceptions.RequestException as e:
            return ProbeResult(
                name=self.name,
                passed=False,
                severity=self.severity,
                message=f"Health check failed: {str(e)}",
                details={"error": str(e)}
            )
