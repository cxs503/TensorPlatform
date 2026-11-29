-- 129_mission_undeclared_acceptance.sql
-- The mission API distinguishes an undeclared contract (NULL/not_declared)
-- from a frozen empty legacy snapshot. Bring the schema from 111 in line with
-- that contract without rewriting old rows or weakening its freeze trigger.
BEGIN;

ALTER TABLE tensor_dev_missions
    ALTER COLUMN acceptance_criteria DROP NOT NULL;

ALTER TABLE tensor_dev_missions
    DROP CONSTRAINT IF EXISTS tensor_dev_missions_acceptance_criteria_freeze_source_check;
ALTER TABLE tensor_dev_missions
    ADD CONSTRAINT tensor_dev_missions_acceptance_criteria_freeze_source_check
    CHECK (acceptance_criteria_freeze_source IN (
        'mission_created', 'legacy_start', 'legacy_unfrozen', 'not_declared'
    ));

-- Preserve the legacy defaults and protect_frozen_mission_acceptance_criteria:
-- existing snapshots remain immutable and cannot be relabelled as predeclared.
COMMIT;
