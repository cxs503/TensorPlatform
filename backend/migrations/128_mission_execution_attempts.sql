-- 128: Observed execution attempts for the existing mission protocol.
-- An attempt is an ownership interval, not a second task state machine and not
-- an acceptance verdict. The opaque public UUID is unrelated to claim_token.
-- No historical claims are reconstructed: legacy active work is recorded only
-- when next observed, with unknown claim/start timestamps left NULL.
BEGIN;

CREATE TABLE IF NOT EXISTS tensor_mission_execution_attempts (
    attempt_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    mission_id BIGINT NOT NULL REFERENCES tensor_dev_missions(id) ON DELETE CASCADE,
    organization_id BIGINT NOT NULL REFERENCES organizations(id),
    attempt_number INTEGER NOT NULL CHECK (attempt_number > 0),
    worker_id TEXT,
    claimed_user_id BIGINT,
    runner TEXT NOT NULL,
    model TEXT,
    session_id BIGINT,
    agent_session_id UUID,
    status TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('claim', 'reclaim', 'ownership_change', 'legacy_observed')),
    observed_at TIMESTAMPTZ NOT NULL,
    claimed_at TIMESTAMPTZ,
    started_at TIMESTAMPTZ,
    heartbeat_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    end_reason TEXT,
    fail_stage TEXT,
    -- This is the mission's cumulative snapshot, not per-attempt expenditure.
    mission_budget_used JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (mission_id, attempt_number),
    CHECK ((finished_at IS NULL AND end_reason IS NULL AND status IN ('claimed', 'running'))
        OR (finished_at IS NOT NULL AND end_reason IS NOT NULL))
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_mission_execution_attempt_active
    ON tensor_mission_execution_attempts (mission_id) WHERE finished_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_mission_execution_attempt_history
    ON tensor_mission_execution_attempts (organization_id, mission_id, attempt_number DESC);

CREATE OR REPLACE FUNCTION protect_mission_execution_attempt()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        -- Preserve the existing mission retention/deletion behavior. Direct
        -- ledger deletion is refused; deletion of the parent may cascade.
        IF NOT EXISTS (SELECT 1 FROM tensor_dev_missions WHERE id = OLD.mission_id) THEN
            RETURN OLD;
        END IF;
        RAISE EXCEPTION 'mission execution attempts are append-only'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.finished_at IS NOT NULL AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'settled mission execution attempt % is immutable', OLD.attempt_id
            USING ERRCODE = 'check_violation';
    END IF;
    IF ROW(NEW.attempt_id, NEW.mission_id, NEW.organization_id, NEW.attempt_number,
           NEW.worker_id, NEW.claimed_user_id, NEW.runner, NEW.model, NEW.session_id,
           NEW.agent_session_id, NEW.source, NEW.observed_at, NEW.claimed_at)
       IS DISTINCT FROM
       ROW(OLD.attempt_id, OLD.mission_id, OLD.organization_id, OLD.attempt_number,
           OLD.worker_id, OLD.claimed_user_id, OLD.runner, OLD.model, OLD.session_id,
           OLD.agent_session_id, OLD.source, OLD.observed_at, OLD.claimed_at) THEN
        RAISE EXCEPTION 'mission execution attempt identity is immutable'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.started_at IS NOT NULL AND NEW.started_at IS DISTINCT FROM OLD.started_at THEN
        RAISE EXCEPTION 'mission execution attempt start timestamp is immutable'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_protect_mission_execution_attempt
    ON tensor_mission_execution_attempts;
CREATE TRIGGER trg_protect_mission_execution_attempt
    BEFORE UPDATE OR DELETE ON tensor_mission_execution_attempts
    FOR EACH ROW EXECUTE FUNCTION protect_mission_execution_attempt();

CREATE OR REPLACE FUNCTION record_mission_execution_attempt()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    stamp TIMESTAMPTZ := clock_timestamp();
    was_active BOOLEAN := false;
    is_active BOOLEAN;
    ownership_changed BOOLEAN := false;
    token_changed BOOLEAN := false;
    active_id UUID;
    sequence_no INTEGER;
    entry_source TEXT := 'claim';
    closing_status TEXT;
    closing_reason TEXT;
BEGIN
    is_active := NEW.status IN ('claimed', 'running') AND NEW.claim_token IS NOT NULL;
    IF TG_OP = 'UPDATE' THEN
        was_active := OLD.status IN ('claimed', 'running') AND OLD.claim_token IS NOT NULL;
        token_changed := NEW.claim_token IS DISTINCT FROM OLD.claim_token;
        ownership_changed := ROW(NEW.organization_id, NEW.claimed_by, NEW.claimed_user_id, NEW.agent_session_id)
                          IS DISTINCT FROM ROW(OLD.organization_id, OLD.claimed_by, OLD.claimed_user_id, OLD.agent_session_id);
    END IF;

    -- The parent INSERT/UPDATE already serializes writes to this mission. This
    -- preserves a monotonic observed sequence across simultaneous reclaimers.
    SELECT attempt_id INTO active_id FROM tensor_mission_execution_attempts
    WHERE mission_id = NEW.id AND finished_at IS NULL FOR UPDATE;

    IF active_id IS NULL AND was_active THEN
        SELECT COALESCE(MAX(attempt_number), 0) + 1 INTO sequence_no
        FROM tensor_mission_execution_attempts WHERE mission_id = NEW.id;
        INSERT INTO tensor_mission_execution_attempts (
            mission_id, organization_id, attempt_number, worker_id, claimed_user_id,
            runner, model, session_id, agent_session_id, status, source, observed_at,
            heartbeat_at, mission_budget_used
        ) VALUES (
            OLD.id, OLD.organization_id, sequence_no, OLD.claimed_by, OLD.claimed_user_id,
            OLD.runner, OLD.model, OLD.session_id, OLD.agent_session_id, OLD.status,
            'legacy_observed', stamp, OLD.heartbeat_at, COALESCE(OLD.budget_used, '{}'::jsonb)
        ) RETURNING attempt_id INTO active_id;
    END IF;

    IF active_id IS NOT NULL AND (NOT is_active OR token_changed OR ownership_changed OR NOT was_active) THEN
        IF is_active THEN
            closing_status := 'superseded';
            closing_reason := CASE WHEN ownership_changed THEN 'ownership_changed' ELSE 'reclaimed' END;
        ELSIF NEW.status IN ('claimed', 'running') THEN
            closing_status := 'claim_revoked';
            closing_reason := 'claim_revoked';
        ELSE
            closing_status := NEW.status;
            closing_reason := CASE NEW.status
                WHEN 'awaiting_acceptance' THEN 'submitted_for_acceptance'
                WHEN 'awaiting_pr_merge' THEN 'awaiting_pr_merge'
                WHEN 'queued' THEN 'requeued'
                WHEN 'stopped' THEN 'owner_stopped'
                WHEN 'suspended' THEN 'suspended'
                WHEN 'revoked' THEN 'revoked'
                WHEN 'orphan' THEN 'orphaned'
                WHEN 'failed' THEN CASE WHEN NEW.result->>'stop_condition' = 'agent_lost'
                                      THEN 'heartbeat_expired' ELSE 'failed' END
                ELSE 'state_changed'
            END;
        END IF;
        UPDATE tensor_mission_execution_attempts SET
            status = closing_status, finished_at = stamp, end_reason = closing_reason,
            heartbeat_at = GREATEST(heartbeat_at,
                CASE WHEN is_active THEN OLD.heartbeat_at ELSE NEW.heartbeat_at END),
            fail_stage = NEW.fail_stage,
            mission_budget_used = COALESCE(CASE WHEN is_active THEN OLD.budget_used ELSE NEW.budget_used END, '{}'::jsonb)
        WHERE attempt_id = active_id;
        active_id := NULL;
    END IF;

    IF is_active AND active_id IS NULL THEN
        SELECT COALESCE(MAX(attempt_number), 0) + 1 INTO sequence_no
        FROM tensor_mission_execution_attempts WHERE mission_id = NEW.id;
        IF was_active THEN
            entry_source := CASE WHEN ownership_changed THEN 'ownership_change' ELSE 'reclaim' END;
        END IF;
        INSERT INTO tensor_mission_execution_attempts (
            mission_id, organization_id, attempt_number, worker_id, claimed_user_id,
            runner, model, session_id, agent_session_id, status, source, observed_at,
            claimed_at, started_at, heartbeat_at, mission_budget_used
        ) VALUES (
            NEW.id, NEW.organization_id, sequence_no, NEW.claimed_by, NEW.claimed_user_id,
            NEW.runner, NEW.model, NEW.session_id, NEW.agent_session_id, NEW.status,
            entry_source, stamp, stamp, CASE WHEN NEW.status = 'running' THEN stamp END,
            NEW.heartbeat_at, COALESCE(NEW.budget_used, '{}'::jsonb)
        );
    ELSIF is_active THEN
        UPDATE tensor_mission_execution_attempts SET
            status = NEW.status,
            started_at = CASE WHEN started_at IS NULL AND OLD.status = 'claimed' AND NEW.status = 'running'
                              THEN stamp ELSE started_at END,
            heartbeat_at = GREATEST(heartbeat_at, NEW.heartbeat_at),
            mission_budget_used = COALESCE(NEW.budget_used, '{}'::jsonb)
        WHERE attempt_id = active_id;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_record_mission_execution_attempt ON tensor_dev_missions;
CREATE TRIGGER trg_record_mission_execution_attempt
    AFTER INSERT OR UPDATE ON tensor_dev_missions
    FOR EACH ROW EXECUTE FUNCTION record_mission_execution_attempt();

COMMIT;

-- Rollback code paths first, then disable the observation trigger. Preserve the
-- ledger for audit; dropping its table would permanently remove attempt history.
-- DROP TRIGGER IF EXISTS trg_record_mission_execution_attempt ON tensor_dev_missions;
