#!/usr/bin/env python3
"""Tests for API keepalive logic in tp_autoheal."""
import json
import os
import sys
import time
import unittest
from unittest.mock import patch, MagicMock

# Add the ops/taskplane directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'ops', 'taskplane'))

import tp_autoheal


class TestAPIKeepalive(unittest.TestCase):
    def setUp(self):
        # Create a temporary state file
        self.state_file = "/tmp/test_autoheal_state.json"
        self.log_file = "/tmp/test_autoheal.log"
        tp_autoheal.LOG = self.log_file
        tp_autoheal.STATE = self.state_file
        
        # Reset state
        self.state = {
            "restarts": {},
            "disabled": {},
            "api_failures": 0,
            "api_restart_failures": 0,
            "api_last_restart_time": 0,
            "api_disabled": False
        }
        tp_autoheal.save_json(self.state_file, self.state)
    
    def tearDown(self):
        # Clean up
        if os.path.exists(self.state_file):
            os.remove(self.state_file)
        if os.path.exists(self.log_file):
            os.remove(self.log_file)
    
    def test_api_healthy_no_restart(self):
        """Test that no restart is attempted when API is healthy."""
        with patch('tp_autoheal.check_api_health', return_value=(True, True)):
            state = tp_autoheal.handle_api_keepalive(self.state)
            self.assertEqual(state["api_failures"], 0)
            self.assertEqual(state["api_restart_failures"], 0)
            self.assertFalse(state["api_disabled"])
    
    def test_api_down_restart(self):
        """Test that restart is attempted when API is down."""
        with patch('tp_autoheal.check_api_health', return_value=(False, False)):
            with patch('tp_autoheal.restart_api', return_value=True):
                state = tp_autoheal.handle_api_keepalive(self.state)
                self.assertEqual(state["api_failures"], 1)
                self.assertEqual(state["api_restart_failures"], 0)
                self.assertFalse(state["api_disabled"])
    
    def test_api_zombie_no_restart(self):
        """Test that no restart is attempted when API is zombie."""
        with patch('tp_autoheal.check_api_health', return_value=(False, True)):
            state = tp_autoheal.handle_api_keepalive(self.state)
            self.assertEqual(state["api_failures"], 1)
            self.assertEqual(state["api_restart_failures"], 0)
            self.assertFalse(state["api_disabled"])
    
    def test_api_restart_failure(self):
        """Test that restart failure counter is incremented."""
        with patch('tp_autoheal.check_api_health', return_value=(False, False)):
            with patch('tp_autoheal.restart_api', return_value=False):
                state = tp_autoheal.handle_api_keepalive(self.state)
                self.assertEqual(state["api_failures"], 1)
                self.assertEqual(state["api_restart_failures"], 1)
                self.assertFalse(state["api_disabled"])
    
    def test_api_circuit_breaker(self):
        """Test that circuit breaker stops restarts after 3 failures."""
        # Simulate 3 consecutive restart failures
        for i in range(3):
            with patch('tp_autoheal.check_api_health', return_value=(False, False)):
                with patch('tp_autoheal.restart_api', return_value=False):
                    self.state["api_last_restart_time"] = 0  # Reset cooldown
                    self.state = tp_autoheal.handle_api_keepalive(self.state)
        
        # Now the circuit breaker should be active
        # The 4th call should trigger the circuit breaker
        with patch('tp_autoheal.check_api_health', return_value=(False, False)):
            with patch('tp_autoheal.restart_api', return_value=False):
                state = tp_autoheal.handle_api_keepalive(self.state)
                self.assertTrue(state["api_disabled"])
                self.assertEqual(state["api_restart_failures"], 3)


if __name__ == '__main__':
    unittest.main()
