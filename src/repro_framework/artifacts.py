"""Artifact sha256 ledger (acceptance A5).

Defines the ``experiment_artifacts`` table (created idempotently) and
registers artifact files with their sha256 digests. Every record carries a
sha256 — the missing-rate acceptance is enforced by the schema itself
(``sha256 CHAR(64) NOT NULL``).
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

DDL_EXPERIMENT_ARTIFACTS = """
CREATE TABLE IF NOT EXISTS experiment_artifacts (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    experiment_id TEXT NOT NULL,
    run_id        TEXT NOT NULL,
    node          TEXT NOT NULL DEFAULT 'local',
    artifact_name TEXT NOT NULL,
    path          TEXT NOT NULL,
    size_bytes    BIGINT NOT NULL,
    sha256        CHAR(64) NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_experiment_artifacts_exp
    ON experiment_artifacts (experiment_id, run_id);
"""

#: Default DSN for the platform database (unix socket, service account).
DEFAULT_DSN = "postgresql://postgres@/tensorplatform?host=/var/run/postgresql"


def sha256_file(path: str | Path) -> str:
    """Streaming sha256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def register_artifacts(
    experiment_id: str,
    run_id: str,
    paths: Iterable[str | Path],
    node: str = "local",
    dsn: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Register artifact files in ``experiment_artifacts``.

    Returns one record dict per file (with the computed sha256). Uses
    psycopg2 when available; otherwise falls back to a JSONL sidecar so the
    mechanism also works in CI without a database.
    """
    dsn = dsn or os.environ.get("REPRO_FRAMEWORK_DSN", DEFAULT_DSN)
    records: List[Dict[str, Any]] = []
    for p in paths:
        p = Path(p)
        if not p.exists():
            raise FileNotFoundError(p)
        records.append(
            {
                "experiment_id": experiment_id,
                "run_id": run_id,
                "node": node,
                "artifact_name": p.name,
                "path": str(p),
                "size_bytes": p.stat().st_size,
                "sha256": sha256_file(p),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    try:
        import psycopg2

        conn = psycopg2.connect(dsn)
        try:
            with conn.cursor() as cur:
                cur.execute(DDL_EXPERIMENT_ARTIFACTS)
                for rec in records:
                    cur.execute(
                        """
                        INSERT INTO experiment_artifacts
                            (experiment_id, run_id, node, artifact_name,
                             path, size_bytes, sha256, created_at)
                        VALUES (%(experiment_id)s, %(run_id)s, %(node)s,
                                %(artifact_name)s, %(path)s, %(size_bytes)s,
                                %(sha256)s, %(created_at)s)
                        """,
                        rec,
                    )
            conn.commit()
        finally:
            conn.close()
    except ImportError:
        sidecar = Path(os.environ.get("REPRO_FRAMEWORK_SIDECAR",
                                       "runs/m34463/experiment_artifacts.jsonl"))
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        with open(sidecar, "a", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")
    return records
