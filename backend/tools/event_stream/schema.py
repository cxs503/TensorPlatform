"""
Event Schema Definitions
Zero domain semantics: generic fields entity_type, entity_id, action, timestamp, payload.
"""
from typing import Any, Dict, Optional
from datetime import datetime
from pydantic import BaseModel, Field, validator


class AuditEvent(BaseModel):
    event_id: str = Field(..., description="Unique event identifier")
    entity_type: str = Field(..., description="Type of entity (e.g., campaign_node, task, artifact)")
    entity_id: str = Field(..., description="ID of the entity")
    action: str = Field(..., description="Action performed (e.g., created, updated, failed)")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Event payload")
    prev_hash: Optional[str] = Field(None, description="SHA256 hash of previous event")
    event_hash: Optional[str] = Field(None, description="SHA256 hash of current event")

    @validator('action')
    def validate_action(cls, v):
        allowed = {'created', 'updated', 'deleted', 'failed', 'completed', 'timeout', 'rollback', 'alert'}
        if v not in allowed:
            raise ValueError(f"Action must be one of {allowed}")
        return v
