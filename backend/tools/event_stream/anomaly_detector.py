"""
Anomaly Detection Rules Engine
"""
from typing import Dict, List, Optional
from collections import defaultdict


class AnomalyDetector:
    def __init__(self):
        self.event_history: List[Dict] = []
        self.alerts: List[Dict] = []
        # Configuration
        self.consecutive_failures_threshold = 3
        self.rollback_actions = {'rollback', 'reverted'}
        self.timeout_action = 'timeout'

    def process_event(self, event: Dict) -> Optional[List[Dict]]:
        """Process event and check for anomalies"""
        self.event_history.append(event)
        alerts = []

        # Rule 1: Consecutive failures
        if event.get('action') == 'failed':
            entity = event.get('entity_id')
            consecutive = 0
            for e in reversed(self.event_history):
                if e.get('entity_id') == entity and e.get('action') == 'failed':
                    consecutive += 1
                else:
                    break
            if consecutive >= self.consecutive_failures_threshold:
                alert = {
                    'type': 'consecutive_failures',
                    'entity_id': entity,
                    'count': consecutive,
                    'timestamp': event.get('timestamp')
                }
                alerts.append(alert)

        # Rule 2: State rollback
        if event.get('action') in self.rollback_actions:
            alert = {
                'type': 'state_rollback',
                'entity_id': event.get('entity_id'),
                'timestamp': event.get('timestamp')
            }
            alerts.append(alert)

        # Rule 3: Timeout
        if event.get('action') == self.timeout_action:
            alert = {
                'type': 'timeout',
                'entity_id': event.get('entity_id'),
                'timestamp': event.get('timestamp')
            }
            alerts.append(alert)

        # Rule 4: Missing artifact
        if event.get('action') == 'completed':
            payload = event.get('payload', {})
            if 'artifact_url' not in payload and 'artifact' not in payload:
                alert = {
                    'type': 'missing_artifact',
                    'entity_id': event.get('entity_id'),
                    'timestamp': event.get('timestamp')
                }
                alerts.append(alert)

        # Rule 5: Rapid state changes (simplified: >10 events/sec for same entity)
        if len(self.event_history) >= 2:
            entity = event.get('entity_id')
            recent = [e for e in self.event_history if e.get('entity_id') == entity]
            if len(recent) > 10:
                # Check time span
                try:
                    from datetime import datetime
                    t1 = datetime.fromisoformat(recent[0]['timestamp'])
                    t2 = datetime.fromisoformat(recent[-1]['timestamp'])
                    if (t2 - t1).total_seconds() < 1.0:
                        alert = {
                            'type': 'rapid_state_changes',
                            'entity_id': entity,
                            'count': len(recent),
                            'timestamp': event.get('timestamp')
                        }
                        alerts.append(alert)
                except Exception:
                    pass

        if alerts:
            self.alerts.extend(alerts)
            return alerts
        return None
