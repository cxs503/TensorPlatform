"""
G-SAMPLE ORM Model — 通用样本库存储（domain-neutral）。

The table carries no domain vocabulary: ``domain`` is an opaque label and
``inputs`` / ``outputs`` are free-form JSON payloads.  Domain semantics live
in the producing artifacts and in profile data, never here.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (JSON, Column, DateTime, Index, Integer, String)

from database.config import Base


class GSample(Base):
    """Generic sample record of the G-SAMPLE corpus."""

    __tablename__ = "g_samples"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sample_id = Column(String(128), nullable=False, unique=True, index=True)
    domain = Column(String(64), nullable=False, index=True)
    case_id = Column(String(128), nullable=False)
    source_ref = Column(String(512), nullable=False)
    inputs = Column(JSON, nullable=False)
    outputs = Column(JSON, nullable=False)
    reference = Column(JSON, nullable=True)
    error_pct = Column(JSON, nullable=True)
    validation_status = Column(String(32), nullable=False)
    evidence_level = Column(String(32), nullable=True)
    tags = Column(JSON, nullable=True)
    provenance = Column(JSON, nullable=False)
    record_digest = Column(String(64), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_g_samples_domain_status", "domain", "validation_status"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sample_id": self.sample_id,
            "domain": self.domain,
            "case_id": self.case_id,
            "source_ref": self.source_ref,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "reference": self.reference,
            "error_pct": self.error_pct,
            "validation_status": self.validation_status,
            "evidence_level": self.evidence_level,
            "tags": self.tags,
            "provenance": self.provenance,
            "record_digest": self.record_digest,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
