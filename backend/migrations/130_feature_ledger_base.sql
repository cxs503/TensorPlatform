-- 130_feature_ledger_base.sql
-- Mission task_key admission reads this existing board ledger. Its production
-- schema was captured in backend/tests/assets/missions_boundary_schema.sql,
-- but was missing from the reproducible factory migration chain. Create only
-- the absent table, with the same columns, defaults and uniqueness constraints.
-- Existing production tables and data are deliberately left untouched; anchors
-- are business records and are not fabricated or seeded by this migration.
BEGIN;

CREATE TABLE IF NOT EXISTS feature_ledger (
    id SERIAL PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    domain TEXT NOT NULL,
    source TEXT NOT NULL,
    acceptance TEXT NOT NULL,
    ledger_group TEXT,
    status TEXT NOT NULL DEFAULT 'planned',
    evidence TEXT,
    mission_id BIGINT,
    created_at TIMESTAMPTZ DEFAULT now(),
    done_at TIMESTAMPTZ
);

COMMIT;
