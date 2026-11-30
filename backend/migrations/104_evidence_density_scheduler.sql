-- 104: evidence-density task scheduler — dynamic weight allocation (m28559)
--
-- Self-optimising scheduling dimension: each task has an evidence profile
-- (count / quality / coverage / need) from which an evidence density [0,1] is
-- derived; the scheduler allocates a dynamic weight (base * (1-density)^gamma)
-- so under-evidenced tasks are pulled forward and over-evidenced tasks pushed
-- back.  The schedule is deterministic and recomputable — as evidence
-- accumulates the queue re-orders itself (the self-optimisation loop).
--
-- Zero domain semantics: no vocabulary of any tenant domain is stored or
-- constrained here — only evidence counts, quality weights, coverage and
-- scheduling weights.
--
-- Idempotent: every statement is IF NOT EXISTS / guarded, so re-running on a
-- partially migrated database is a no-op.

BEGIN;

-- ── 1. weight-config registry (adjustable, versioned, auditable) ─────────
CREATE TABLE IF NOT EXISTS evidence_density_config (
    id              BIGSERIAL PRIMARY KEY,
    version         INTEGER NOT NULL,
    -- {"base_weight":1.0,"gamma":1.0,"volume_weight":0.4,"quality_weight":0.3,"coverage_weight":0.3}
    config          JSONB NOT NULL,
    signature       CHAR(16) NOT NULL,
    active          BOOLEAN NOT NULL DEFAULT TRUE,
    note            TEXT DEFAULT '',
    created_by      BIGINT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_evidence_density_config_sum CHECK (
        abs( (config->>'volume_weight')::numeric
           + (config->>'quality_weight')::numeric
           + (config->>'coverage_weight')::numeric - 1.0) <= 0.000001
        AND (config->>'volume_weight')::numeric >= 0
        AND (config->>'quality_weight')::numeric >= 0
        AND (config->>'coverage_weight')::numeric >= 0
        AND (config->>'base_weight')::numeric > 0
        AND (config->>'gamma')::numeric > 0
    )
);

-- ── 2. append-only schedule log (self-optimisation audit) ────────────────
-- Every computed schedule is recorded; a schedule row is never overwritten.
CREATE TABLE IF NOT EXISTS evidence_density_schedule_log (
    id              BIGSERIAL PRIMARY KEY,
    config_version  INTEGER NOT NULL DEFAULT 0,
    signature       CHAR(16) NOT NULL,
    pool_size       INTEGER NOT NULL,
    schedule        JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ── 3. evidence-density fields on the mission row ────────────────────────
-- The scheduler can annotate a mission with its last computed density/weight
-- so the queue order is visible and auditable per mission.
ALTER TABLE tensor_dev_missions
    ADD COLUMN IF NOT EXISTS evidence_density NUMERIC(8,6);

ALTER TABLE tensor_dev_missions
    ADD COLUMN IF NOT EXISTS evidence_weight NUMERIC(12,6);

ALTER TABLE tensor_dev_missions
    ADD COLUMN IF NOT EXISTS evidence_density_config_version INTEGER;

CREATE INDEX IF NOT EXISTS ix_tensor_dev_missions_evidence_density
    ON tensor_dev_missions (organization_id, evidence_density DESC, created_at ASC);

COMMIT;
