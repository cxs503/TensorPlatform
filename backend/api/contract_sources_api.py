"""Contract-sources API (P465W2-N08): three machine-judgeable contract endpoints.

One endpoint per contract source; each validates a consumer-side input against
the canonical producer contract and returns a verdict. Semantic violations
(unknown task type, param/type mismatch, event schema drift, missing or
invalid evidence level) are rejected with HTTP 422 — the same status FastAPI
uses for malformed bodies, so "invalid input -> 422" holds uniformly.

* POST /contract-sources/task-vocabulary/validate
* POST /contract-sources/event-schema/parse
* POST /contract-sources/capability-registry/validate
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.core.domain_bindings import bind_declared
from api.deps import require_auth

ContractViolation = bind_declared("contracts.violation")
EventConsumer = bind_declared("contracts.events.consumer")
RegistryCompletenessChecker = bind_declared("contracts.registry.checker")
SchemaDriftError = bind_declared("contracts.events.drift")
TaskVocabularyConsumer = bind_declared("contracts.tasks.consumer")
capability_registry_contract = bind_declared("contracts.registry.load")
event_schema_contract = bind_declared("contracts.events.load")
task_vocabulary_contract = bind_declared("contracts.tasks.load")

router = APIRouter(prefix="/contract-sources", tags=["contract-sources"])


class TaskSpecBody(BaseModel):
    task_type: str = Field(min_length=1, max_length=64)
    params: dict[str, Any] = Field(default_factory=dict)


class EventParseBody(BaseModel):
    event: dict[str, Any]
    consumer_version: int = Field(default=1, ge=1, le=2)


class DeclarationBody(BaseModel):
    capability: str = Field(min_length=2, max_length=160)
    evidence_level: str | None = Field(default=None, max_length=32)
    evidence_ref: str | None = Field(default=None, max_length=240)


@router.post("/task-vocabulary/validate", dependencies=[Depends(require_auth)])
def validate_task_spec(body: TaskSpecBody) -> dict[str, Any]:
    """Consumer validates one task spec against the 100-type task vocabulary."""
    doc = task_vocabulary_contract()
    consumer = TaskVocabularyConsumer(doc)
    try:
        result = consumer.validate(body.task_type, body.params)
    except ContractViolation as exc:
        raise HTTPException(status_code=422, detail={"error": exc.code, "diffs": exc.diffs})
    return {"ok": True, "task_type": body.task_type, **result}


@router.post("/event-schema/parse", dependencies=[Depends(require_auth)])
def parse_event(body: EventParseBody) -> dict[str, Any]:
    """A consumer pinned to ``consumer_version`` parses one event.

    v1 consumers parse v2 events: missing optional fields get their declared
    defaults, v2-only fields are ignored. Type drift on any shared field is
    rejected with 422.
    """
    doc = event_schema_contract(body.consumer_version)
    consumer = EventConsumer(doc)
    try:
        result = consumer.parse(body.event)
    except SchemaDriftError as exc:
        raise HTTPException(status_code=422, detail={"error": exc.code, "diffs": exc.diffs})
    except ContractViolation as exc:
        raise HTTPException(status_code=422, detail={"error": exc.code, "diffs": exc.diffs})
    return {"ok": True, "consumer_version": body.consumer_version, **result}


@router.post("/capability-registry/validate", dependencies=[Depends(require_auth)])
def validate_declaration(body: DeclarationBody) -> dict[str, Any]:
    """Validate one capability declaration: evidence level must be present and
    a member of the canonical five-level set."""
    doc = capability_registry_contract()
    checker = RegistryCompletenessChecker(doc)
    try:
        result = checker.validate_declaration(body.capability, body.evidence_level)
    except ContractViolation as exc:
        raise HTTPException(status_code=422, detail={"error": exc.code, "diffs": exc.diffs})
    return {"ok": True, **result}
