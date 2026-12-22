"""Reference Anchors — uncertainty floor registration table.

Each row anchors a reference value with its uncertainty budget,
measurement method, provenance, and a SHA-256 digest of the
underlying artifact (CSV, PDF, dataset URI, etc.).

Domain-neutral: no ship-domain vocabulary lives in this module.
All domain semantics are injected via API payloads / external
artifacts.
"""
from __future__ import annotations

from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Text,
    UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from database.config import Base

# Portable JSON column (PG→JSONB, others→JSON)
from models.core import JSONColumn


class ReferenceAnchor(Base):
    """Registered reference value with uncertainty floor metadata."""
    __tablename__ = "reference_anchors"

    id = Column(Integer, primary_key=True, autoincrement=True)
    slug = Column(String(128), nullable=False, unique=True, index=True)
    value = Column(Float, nullable=False)
    u_ref = Column(Float, nullable=True)  # None = missing (GAP)
    u_ref_k = Column(Integer, nullable=True, default=2)  # coverage factor
    method_spread = Column(Float, nullable=True)  # inter-method spread
    source = Column(String(256), nullable=True)  # short label
    provenance_sha256 = Column(String(64), nullable=True)  # artifact hash
    domain_display = Column(String(128), nullable=True)  # human label (from config)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_refanchor_slug", "slug"),
        Index("ix_refanchor_source", "source"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "slug": self.slug,
            "value": self.value,
            "u_ref": self.u_ref,
            "u_ref_k": self.u_ref_k,
            "method_spread": self.method_spread,
            "source": self.source,
            "provenance_sha256": self.provenance_sha256,
            "domain_display": self.domain_display,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
