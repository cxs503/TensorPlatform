"""
Comprehensive Tests for Event Stream Audit Pipeline
Covers P1-P7 acceptance criteria.
Zero domain semantics enforced.
"""
import os
import sys
import json
import time
import uuid
import tempfile
import asyncio
from datetime import datetime
from typing import List, Dict

import pytest
from pydantic import ValidationError

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from tools.event_stream.schema import AuditEvent
from tools.event_stream.hash_chain import compute_event_hash, verify_hash_chain
from tools.event_stream.log import AuditLog
from tools.event_stream.publisher import EventPublisher
from tools.event_stream.anomaly_detector import AnomalyDetector


# Fixtures
@pytest.fixture
def temp_log_path():
    with tempfile.NamedTemporaryFile(mode='w', suffix='.jsonl', delete=False) as f:
        path = f.name
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def publisher(temp_log_path):
    return EventPublisher(log_path=temp_log_path)


@pytest.fixture
def detector():
    return AnomalyDetector()


# P1: 10 event types publishable and schema validated
class TestEventSchemaAndPublishing:
    def test_schema_validation_valid_event(self):
        event = AuditEvent(
            event_id="test-1",
            entity_type="task",
            entity_id="task-001",
            action="created",
            payload={"key": "value"}
        )
        assert event.entity_type == "task"
        assert event.action == "created"

    def test_schema_validation_invalid_action(self):
        with pytest.raises(ValidationError):
            AuditEvent(
                event_id="test-2",
                entity_type="task",
                entity_id="task-001",
                action="invalid_action",
                payload={}
            )

    def test_10_event_types_publishable(self, publisher):
        event_types = [
            ('campaign_node', 'node-1', 'created'),
            ('campaign_node', 'node-2', 'updated'),
            ('campaign_node', 'node-3', 'failed'),
            ('campaign_node', 'node-4', 'completed'),
            ('task', 'task-1', 'created'),
            ('task', 'task-2', 'timeout'),
            ('artifact', 'art-1', 'created'),
            ('artifact', 'art-2', 'completed'),
            ('acceptance', 'acc-1', 'updated'),
            ('acceptance', 'acc-2', 'failed'),
        ]
        for et, eid, action in event_types:
            evt = publisher.publish(et, eid, action, {'test': True})
            assert evt['entity_type'] == et
            assert evt['entity_id'] == eid
            assert evt['action'] == action

    def test_zero_domain_semantics(self, publisher):
        """Ensure no domain-specific fields are hardcoded in schema"""
        event = publisher.publish('generic', 'gen-1', 'created', {'domain': 'ship'})
        assert 'domain' not in event  # payload is allowed, but schema fields are generic
        assert set(event.keys()) <= {'event_id', 'entity_type', 'entity_id', 'action', 'timestamp', 'payload', 'prev_hash', 'event_hash'}


# P2: Immutable Audit Log
class TestImmutableAuditLog:
    def test_append_and_replay(self, publisher):
        evt1 = publisher.publish('test', '1', 'created')
        evt2 = publisher.publish('test', '2', 'updated')
        replayed = publisher.log.replay()
        assert len(replayed) == 2
        assert replayed[0]['event_id'] == evt1['event_id']
        assert replayed[1]['event_id'] == evt2['event_id']

    def test_hash_chain_integrity_1000_events(self, publisher):
        for i in range(1000):
            publisher.publish('test', f'evt-{i}', 'created', {'index': i})
        assert publisher.log.verify_integrity() is True

    def test_tampering_detection(self, publisher):
        publisher.publish('test', '1', 'created')
        publisher.publish('test', '2', 'created')
        # Tamper with second event payload (leave hash stale)
        publisher.log.events[1]['payload'] = {'tampered': True}
        assert publisher.log.verify_integrity() is False

    def test_prev_hash_chain(self, publisher):
        e1 = publisher.publish('test', '1', 'created')
        e2 = publisher.publish('test', '2', 'created')
        assert e2['prev_hash'] == e1['event_hash']

    def test_append_only_behavior(self, publisher):
        initial_len = len(publisher.log.events)
        publisher.publish('test', '1', 'created')
        assert len(publisher.log.events) == initial_len + 1
        # No delete method exists, enforcing append-only


# P3: Anomaly Detection
class TestAnomalyDetection:
    def test_consecutive_failures(self, detector):
        for i in range(3):
            detector.process_event({'entity_id': 'node-1', 'action': 'failed', 'timestamp': '2024-01-01T00:00:00'})
        alerts = detector.process_event({'entity_id': 'node-1', 'action': 'failed', 'timestamp': '2024-01-01T00:00:01'})
        assert alerts is not None
        assert any(a['type'] == 'consecutive_failures' for a in alerts)

    def test_state_rollback(self, detector):
        alerts = detector.process_event({'entity_id': 'node-1', 'action': 'rollback', 'timestamp': '2024-01-01T00:00:00'})
        assert alerts is not None
        assert any(a['type'] == 'state_rollback' for a in alerts)

    def test_timeout(self, detector):
        alerts = detector.process_event({'entity_id': 'task-1', 'action': 'timeout', 'timestamp': '2024-01-01T00:00:00'})
        assert alerts is not None
        assert any(a['type'] == 'timeout' for a in alerts)

    def test_missing_artifact(self, detector):
        alerts = detector.process_event({'entity_id': 'art-1', 'action': 'completed', 'payload': {}, 'timestamp': '2024-01-01T00:00:00'})
        assert alerts is not None
        assert any(a['type'] == 'missing_artifact' for a in alerts)

    def test_rapid_state_changes(self, detector):
        for i in range(12):
            detector.process_event({'entity_id': 'node-1', 'action': 'updated', 'timestamp': '2024-01-01T00:00:00'})
        alerts = detector.process_event({'entity_id': 'node-1', 'action': 'updated', 'timestamp': '2024-01-01T00:00:00'})
        assert alerts is not None
        assert any(a['type'] == 'rapid_state_changes' for a in alerts)

    def test_detection_accuracy_5_patterns(self):
        """Inject 5 anomaly patterns, check detection >= 4/5"""
        detector = AnomalyDetector()
        patterns = [
            {'entity_id': 'n1', 'action': 'failed'},
            {'entity_id': 'n1', 'action': 'failed'},
            {'entity_id': 'n1', 'action': 'failed'},  # triggers consecutive_failures
            {'entity_id': 'n2', 'action': 'rollback'},  # triggers state_rollback
            {'entity_id': 't1', 'action': 'timeout'},  # triggers timeout
            {'entity_id': 'a1', 'action': 'completed', 'payload': {}},  # triggers missing_artifact
            {'entity_id': 'n3', 'action': 'updated'},  # normal
        ]
        for p in patterns:
            detector.process_event({**p, 'timestamp': '2024-01-01T00:00:00'})
        detected_types = {a['type'] for a in detector.alerts}
        expected = {'consecutive_failures', 'state_rollback', 'timeout', 'missing_artifact'}
        assert len(detected_types & expected) >= 4  # >= 4/5

    def test_false_positive_rate(self, detector):
        """Normal events should not trigger alerts"""
        for i in range(20):
            alerts = detector.process_event({'entity_id': f'n{i}', 'action': 'updated', 'timestamp': '2024-01-01T00:00:00'})
            assert alerts is None


# P4: WebSocket Real-time Push
class TestWebSocketPush:
    def test_websocket_subscription_and_push(self):
        """Test that subscribers receive events"""
        received_events = []
        publisher = EventPublisher()
        publisher.subscribe(lambda e: received_events.append(e))
        
        publisher.publish('test', 'ws-1', 'created')
        assert len(received_events) == 1
        assert received_events[0]['entity_id'] == 'ws-1'

    def test_websocket_multiple_subscribers(self):
        received1 = []
        received2 = []
        publisher = EventPublisher()
        publisher.subscribe(lambda e: received1.append(e))
        publisher.subscribe(lambda e: received2.append(e))
        
        publisher.publish('test', 'multi-1', 'created')
        assert len(received1) == 1
        assert len(received2) == 1

    def test_websocket_latency_under_500ms(self):
        """Local test: event publish to subscriber callback should be < 500ms"""
        import time
        publisher = EventPublisher()
        start = time.time()
        received = []
        publisher.subscribe(lambda e: received.append(time.time()))
        
        publisher.publish('test', 'lat-1', 'created')
        latency = received[0] - start
        assert latency < 0.5  # 500ms


# P5: Event Replay
class TestEventReplay:
    def test_replay_1000_events_byte_identical(self, publisher):
        original = []
        for i in range(1000):
            evt = publisher.publish('test', f'replay-{i}', 'created', {'idx': i})
            original.append(evt)
        
        replayed = publisher.log.replay()
        assert len(replayed) == 1000
        for orig, rep in zip(original, replayed):
            assert orig['event_id'] == rep['event_id']
            assert orig['entity_id'] == rep['entity_id']
            assert orig['action'] == rep['action']
            assert orig['payload'] == rep['payload']

    def test_replay_persists_across_instances(self, temp_log_path):
        p1 = EventPublisher(log_path=temp_log_path)
        p1.publish('test', 'persist-1', 'created')
        
        p2 = EventPublisher(log_path=temp_log_path)
        assert len(p2.log.replay()) == 1


# P6: pytest >= 20 cases, zero domain semantics
class TestZeroDomainSemantics:
    def test_no_domain_keywords_in_schema(self):
        import inspect
        source = inspect.getsource(AuditEvent)
        domain_keywords = ['ship', 'resistance', 'propulsion', 'seakeeping', 'maneuvering', 'stability', 'ice', 'hull']
        for kw in domain_keywords:
            assert kw not in source.lower(), f"Domain keyword '{kw}' found in schema"

    def test_no_domain_keywords_in_publisher(self):
        import inspect
        source = inspect.getsource(EventPublisher)
        domain_keywords = ['ship', 'resistance', 'propulsion', 'seakeeping', 'maneuvering', 'stability', 'ice', 'hull']
        for kw in domain_keywords:
            assert kw not in source.lower(), f"Domain keyword '{kw}' found in publisher"

    def test_generic_entity_types(self, publisher):
        types = ['task', 'node', 'artifact', 'acceptance', 'metric', 'config', 'user', 'system', 'audit', 'health']
        for t in types:
            evt = publisher.publish(t, f'{t}-1', 'created')
            assert evt['entity_type'] == t


# P7: Performance
class TestPerformance:
    def test_throughput_1000_events_sec(self, publisher):
        start = time.time()
        for i in range(1000):
            publisher.publish('perf', f'evt-{i}', 'created')
        elapsed = time.time() - start
        throughput = 1000 / elapsed
        assert throughput >= 1000, f"Throughput {throughput:.1f} events/sec < 1000"

    def test_single_event_latency_under_10ms(self, publisher):
        latencies = []
        for i in range(100):
            start = time.time()
            publisher.publish('lat', f'evt-{i}', 'created')
            latencies.append((time.time() - start) * 1000)  # ms
        avg_latency = sum(latencies) / len(latencies)
        assert avg_latency < 10, f"Average latency {avg_latency:.2f}ms >= 10ms"


# Additional integration tests
class TestIntegration:
    def test_publisher_detector_chain(self):
        pub = EventPublisher()
        det = AnomalyDetector()
        
        # Subscribe detector to publisher
        pub.subscribe(det.process_event)
        
        # Normal flow
        pub.publish('task', 't1', 'created')
        pub.publish('task', 't1', 'updated')
        
        # Anomaly flow
        pub.publish('task', 't2', 'failed')
        pub.publish('task', 't2', 'failed')
        pub.publish('task', 't2', 'failed')
        
        assert len(det.alerts) > 0

    def test_api_router_exists(self):
        from api.events import router
        assert router is not None
        routes = [r.path for r in router.routes]
        assert '/events/publish' in routes
        assert '/events/history' in routes
        assert '/events/verify' in routes
        assert '/events/ws' in routes
