"""G-SAMPLE — generic sample-library mechanism (schema + backfill pipeline).

Domain-neutral by construction (platform iron rule: zero domain semantics in
backend code):

``schema``    loads ``schemas/g_sample.schema.json`` (draft 2020-12), merges
              optional *profile* fragments (JSON Schema data, injected — never
              hardcoded) and validates records;
``backfill``  ingests sample records from JSONL/JSON artifacts, validates,
              dedupes on a content digest of the canonical record and writes
              the accepted corpus plus a machine-readable report whose numbers
              are all computed from the records as read;
``store``     idempotent load of accepted records into the ``g_samples``
              table (SQLAlchemy Core; PG in production, SQLite in CI) and an
              audit that reads its numbers back from the store.

Domain vocabulary (labels, input/output keys, physical ranges) arrives
through the record values and profile data; no module here names a
discipline, a geometry class or a solver.
"""
from __future__ import annotations

from .backfill import (GENERATOR, backfill, file_sha256, iter_records,
                       record_digest)
from .schema import (SCHEMA_VERSION, DEFAULT_SCHEMA_PATH, load_schema,
                     make_validator, merge_profile, validate_record)

__all__ = [
    "DEFAULT_SCHEMA_PATH",
    "GENERATOR",
    "SCHEMA_VERSION",
    "backfill",
    "file_sha256",
    "iter_records",
    "load_schema",
    "make_validator",
    "merge_profile",
    "record_digest",
    "validate_record",
]
__version__ = "1.0.0"
