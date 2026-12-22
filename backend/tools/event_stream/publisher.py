"""
Event Stream Publisher
"""
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime
from .schema import AuditEvent
from .log import AuditLog
from .hash_chain import compute_event_hash


class EventPublisher:
    def __init__(self, log_path: str = "audit_log.jsonl"):
        self.log = AuditLog(log_path)
        self.subscribers: List[callable] = []

    def publish(self, entity_type: str, entity_id: str, action: str, payload: Optional[Dict] = None) -> Dict:
        """Publish a structured event"""
        event_data = {
            'event_id': str(uuid.uuid4()),
            'entity_type': entity_type,
            'entity_id': entity_id,
            'action': action,
            'timestamp': datetime.utcnow().isoformat(),
            'payload': payload or {}
        }
        # Validate against schema
        event = AuditEvent(**event_data)
        event_dict = event.dict()

        # Append to log
        saved_event = self.log.append(event_dict)

        # Notify subscribers
        for sub in self.subscribers:
            try:
                sub(saved_event)
            except Exception:
                pass  # Isolate subscriber failures

        return saved_event

    def subscribe(self, callback: callable):
        """Register a subscriber for real-time events"""
        self.subscribers.append(callback)

    def get_events(self, entity_type: Optional[str] = None, limit: int = 100) -> List[Dict]:
        """Get recent events, optionally filtered by entity_type"""
        events = self.log.replay()
        if entity_type:
            events = [e for e in events if e.get('entity_type') == entity_type]
        return events[-limit:]
