"""
Tests for TensorPlatform Probes.
"""
import json
import os
import sys
import pytest
import tempfile
from unittest.mock import patch, MagicMock

# Add src to path
_SRC_DIR = os.path.join(os.path.dirname(__file__), '..', 'src')
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from tensorplatform.probes.base import ProbeBase, ProbeResult
from tensorplatform.probes.health import HealthProbe
from tensorplatform.probes.db_read import DBReadProbe
from tensorplatform.probes.write_receipt import WriteReceiptProbe
from tensorplatform.probes.gate import FailClosedGate


class TestProbeBase:
    """Test ProbeBase class."""

    def test_probe_result_to_dict(self):
        """Test ProbeResult.to_dict method."""
        result = ProbeResult(
            name="test_probe",
            passed=True,
            severity="P1",
            message="Test message",
            details={"key": "value"}
        )
        d = result.to_dict()
        assert d["name"] == "test_probe"
        assert d["passed"] is True
        assert d["severity"] == "P1"
        assert d["message"] == "Test message"
        assert d["details"] == {"key": "value"}
        assert "timestamp" in d


class TestHealthProbe:
    """Test HealthProbe class."""

    @patch('requests.get')
    def test_health_check_pass(self, mock_get):
        """Test health check passes."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.elapsed.total_seconds.return_value = 0.1
        mock_get.return_value = mock_response

        probe = HealthProbe(url="http://127.0.0.1:8010/health")
        result = probe.execute()

        assert result.passed is True
        assert result.severity == "P0"
        assert "Health check passed" in result.message

    @patch('requests.get')
    def test_health_check_fail_status(self, mock_get):
        """Test health check fails with non-200 status."""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_get.return_value = mock_response

        probe = HealthProbe(url="http://127.0.0.1:8010/health")
        result = probe.execute()

        assert result.passed is False
        assert result.severity == "P0"
        assert "500" in result.message

    @patch('requests.get')
    def test_health_check_fail_exception(self, mock_get):
        """Test health check fails with exception."""
        import requests
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection refused")

        probe = HealthProbe(url="http://127.0.0.1:8010/health")
        result = probe.execute()

        assert result.passed is False
        assert result.severity == "P0"
        assert "Connection refused" in result.message


class TestDBReadProbe:
    """Test DBReadProbe class."""

    @patch('requests.get')
    def test_db_read_pass_api(self, mock_get):
        """Test DB read passes via API."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = [{"id": 1}, {"id": 2}]
        mock_get.return_value = mock_response

        probe = DBReadProbe(api_url="http://127.0.0.1:8010/tensor/missions")
        result = probe.execute()

        assert result.passed is True
        assert result.severity == "P0"
        assert "DB read access verified via API" in result.message

    def test_db_read_pass_local_file(self):
        """Test DB read passes via local file."""
        probe = DBReadProbe(api_url="http://127.0.0.1:8010/tensor/missions")
        result = probe.execute()

        # Should fallback to local file check
        assert result.passed is True
        assert result.severity == "P0"


class TestWriteReceiptProbe:
    """Test WriteReceiptProbe class."""

    @patch('requests.post')
    def test_write_receipt_pass_api(self, mock_post):
        """Test write receipt passes via API."""
        mock_response = MagicMock()
        mock_response.status_code = 201
        mock_post.return_value = mock_response

        probe = WriteReceiptProbe(api_url="http://127.0.0.1:8010/tensor/reports")
        result = probe.execute()

        assert result.passed is True
        assert result.severity == "P0"
        assert "Write receipt verified via API" in result.message

    def test_write_receipt_pass_local(self):
        """Test write receipt passes via local file."""
        probe = WriteReceiptProbe(api_url="http://127.0.0.1:8010/tensor/reports")
        result = probe.execute()

        # Should fallback to local file check
        assert result.passed is True
        assert result.severity == "P0"


class TestFailClosedGate:
    """Test FailClosedGate class."""

    def test_gate_all_pass(self):
        """Test gate passes when all probes pass."""
        # Create mock probes that always pass
        mock_probe = MagicMock()
        mock_probe.name = "mock_probe"
        mock_probe.severity = "P0"
        mock_probe.execute.return_value = ProbeResult(
            name="mock_probe",
            passed=True,
            severity="P0",
            message="Mock pass"
        )

        gate = FailClosedGate(probes=[mock_probe], violations_file="/tmp/test_violations.json")
        result = gate.run()

        assert result is True
        assert len(gate.get_results()) == 1

    def test_gate_p0_fail(self):
        """Test gate fails when P0 probe fails."""
        # Create mock probe that fails
        mock_probe = MagicMock()
        mock_probe.name = "mock_probe"
        mock_probe.severity = "P0"
        mock_probe.execute.return_value = ProbeResult(
            name="mock_probe",
            passed=False,
            severity="P0",
            message="Mock fail"
        )

        gate = FailClosedGate(probes=[mock_probe], violations_file="/tmp/test_violations.json")
        result = gate.run()

        assert result is False
        assert os.path.exists("/tmp/test_violations.json")
        
        # Check violations file content
        with open("/tmp/test_violations.json", 'r') as f:
            violations = json.load(f)
        assert len(violations["violations"]) == 1
        assert violations["violations"][0]["name"] == "mock_probe"

    def test_gate_p1_fail(self):
        """Test gate passes when only P1 probe fails."""
        # Create mock probe that fails but is P1
        mock_probe = MagicMock()
        mock_probe.name = "mock_probe"
        mock_probe.severity = "P1"
        mock_probe.execute.return_value = ProbeResult(
            name="mock_probe",
            passed=False,
            severity="P1",
            message="Mock fail P1"
        )

        gate = FailClosedGate(probes=[mock_probe], violations_file="/tmp/test_violations_p1.json")
        result = gate.run()

        assert result is True  # P1 failures don't cause gate failure
        assert not os.path.exists("/tmp/test_violations_p1.json")  # No violations file for P1


class TestNegativeControl:
    """Negative control tests."""

    def test_unauthorized_write_rejected(self):
        """Test that unauthorized write attempts are rejected."""
        # Simulate a scenario where write is denied
        mock_probe = MagicMock()
        mock_probe.name = "write_probe"
        mock_probe.severity = "P0"
        mock_probe.execute.return_value = ProbeResult(
            name="write_probe",
            passed=False,
            severity="P0",
            message="Write denied"
        )

        gate = FailClosedGate(probes=[mock_probe], violations_file="/tmp/test_unauthorized.json")
        result = gate.run()

        assert result is False
        assert os.path.exists("/tmp/test_unauthorized.json")

    def test_idempotency(self):
        """Test that probes are idempotent."""
        probe = HealthProbe(url="http://127.0.0.1:8010/health")
        
        # Run twice
        result1 = probe.execute()
        result2 = probe.execute()
        
        # Results should be consistent (both pass or both fail)
        assert result1.passed == result2.passed
