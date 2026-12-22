"""
Immutable Audit Log (Append-only)
"""
import json
import os
from copy import deepcopy
from typing import List, Dict, Optional
from datetime import datetime
from .hash_chain import compute_event_hash, verify_hash_chain


class AuditLog:
    def __init__(self, log_path: str = "audit_log.jsonl"):
        self.log_path = log_path
        self.events: List[Dict] = []
        self._load()

    def _load(self):
        if os.path.exists(self.log_path):
            with open(self.log_path, 'r') as f:
                for line in f:
                    if line.strip():
                        self.events.append(json.loads(line))

    def append(self, event: Dict) -> Dict:
        """Append event to log, maintaining hash chain"""
        event = deepcopy(event)
        event['prev_hash'] = (self.events[-1].get('event_hash')
                              if self.events else None)
        event['timestamp'] = datetime.utcnow().isoformat()
        event['event_hash'] = compute_event_hash(event)
        # Publish to memory only after the file append has succeeded.
        self._persist(event)
        self.events.append(event)
        return deepcopy(event)

    def _persist(self, event: Dict):
        record = json.dumps(event, default=str) + '\n'
        with open(self.log_path, 'a') as f:
            f.write(record)

    def replay(self) -> List[Dict]:
        """Replay all events from log"""
        return deepcopy(self.events)

    def verify_integrity(self) -> bool:
        """Verify hash chain integrity"""
        return verify_hash_chain(self.events)
