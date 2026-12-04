-- 133_g_sample_base.sql
-- G-SAMPLE generic sample-library store (domain-neutral).
--
-- The table carries no domain vocabulary: `domain` is an opaque label and
-- `inputs` / `outputs` are free-form JSON payloads.  Domain semantics live
-- in the producing artifacts and in profile data, never in this schema.
-- Idempotent: safe to re-run.
BEGIN;

CREATE TABLE IF NOT EXISTS g_samples (
    id SERIAL PRIMARY KEY,
    sample_id VARCHAR(128) NOT NULL UNIQUE,
    domain VARCHAR(64) NOT NULL,
    case_id VARCHAR(128) NOT NULL,
    source_ref VARCHAR(512) NOT NULL,
    inputs JSON NOT NULL,
    outputs JSON NOT NULL,
    reference JSON,
    error_pct JSON,
    validation_status VARCHAR(32) NOT NULL,
    evidence_level VARCHAR(32),
    tags JSON,
    provenance JSON NOT NULL,
    record_digest VARCHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_g_samples_domain_status
    ON g_samples (domain, validation_status);
CREATE INDEX IF NOT EXISTS ix_g_samples_created
    ON g_samples (created_at);

COMMIT;
