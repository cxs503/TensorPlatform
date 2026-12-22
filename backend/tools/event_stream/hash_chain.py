"""
SHA256 Hash Chain for Immutable Audit Log
"""
import hashlib
import json
from typing import Optional


def compute_event_hash(event: dict) -> str:
    """Compute SHA256 hash of an event dict (excluding event_hash field itself)"""
    clean = {k: v for k, v in event.items() if k != 'event_hash'}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, default=str).encode()).hexdigest()


def verify_hash_chain(events: list) -> bool:
    """Verify that the hash chain is intact"""
    if not events:
        return True
    # A full log must start at genesis, not at a self-consistent suffix.
    if events[0].get('prev_hash') is not None:
        return False
    for i, event in enumerate(events):
        expected_hash = compute_event_hash(event)
        if event.get('event_hash') != expected_hash:
            return False
        if i > 0:
            prev_hash = events[i - 1].get('event_hash')
            if event.get('prev_hash') != prev_hash:
                return False
    return True
