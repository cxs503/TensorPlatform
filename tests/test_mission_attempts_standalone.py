"""Real PostgreSQL trigger checks without opening a listening socket.

This deliberately complements, rather than replaces, the HTTP/concurrency suite
in tests/factory/test_mission_execution_attempts.py. PostgreSQL's single-user
backend executes the actual migration against a temporary database cluster.
"""
from __future__ import annotations

from pathlib import Path
import subprocess

import pytest

pgserver = pytest.importorskip("pgserver", reason="install requirements-factory-dev.txt for PostgreSQL binaries")
ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "backend/migrations/128_mission_execution_attempts.sql"


@pytest.fixture(scope="module")
def postgres_single(tmp_path_factory):
    binaries = Path(pgserver.__file__).resolve().parent / "pginstall" / "bin"
    cluster = tmp_path_factory.mktemp("mission-attempt-postgres") / "data"
    initialized = subprocess.run(
        [str(binaries / "initdb"), "-D", str(cluster), "--auth=trust", "--no-locale", "-E", "UTF8"],
        capture_output=True, text=True, timeout=30,
    )
    assert initialized.returncode == 0, initialized.stdout + initialized.stderr

    def execute(sql):
        # With -j the interactive delimiter is an empty line. Preserve comments
        # and SQL text, removing only empty lines so function bodies stay intact.
        command = "\n".join(line for line in sql.splitlines() if line.strip()) + "\n"
        result = subprocess.run(
            [str(binaries / "postgres"), "--single", "-D", str(cluster), "-j", "postgres"],
            input=command, capture_output=True, text=True, timeout=30,
        )
        # The single-user backend may exit 0 after an SQL error; inspect stderr.
        errors = [line for line in result.stderr.splitlines()
                  if any(level in line for level in ("ERROR:", "FATAL:", "PANIC:"))]
        assert result.returncode == 0 and not errors, result.stderr
        return result.stdout

    execute("""
        CREATE TABLE organizations (id BIGINT PRIMARY KEY);
        CREATE TABLE tensor_dev_missions (
            id BIGSERIAL PRIMARY KEY,
            organization_id BIGINT NOT NULL REFERENCES organizations(id),
            status TEXT NOT NULL DEFAULT 'queued', claim_token UUID,
            claimed_by TEXT, claimed_user_id BIGINT, runner TEXT NOT NULL DEFAULT 'native',
            model TEXT, session_id BIGINT, agent_session_id UUID,
            budget_used JSONB NOT NULL DEFAULT '{}'::jsonb,
            result JSONB NOT NULL DEFAULT '{}'::jsonb,
            heartbeat_at TIMESTAMPTZ, fail_stage TEXT
        );
        INSERT INTO organizations VALUES (1);
    """)
    execute(MIGRATION.read_text())
    return execute


@pytest.fixture()
def sql(postgres_single):
    postgres_single("TRUNCATE tensor_dev_missions RESTART IDENTITY CASCADE;")
    return postgres_single


def test_actual_migration_tracks_claim_rotation_and_freezes_submitted_execution(sql):
    sql("""
        INSERT INTO tensor_dev_missions (organization_id) VALUES (1);
        UPDATE tensor_dev_missions SET status='claimed', claim_token=gen_random_uuid(),
            claimed_by='worker', claimed_user_id=3, heartbeat_at=clock_timestamp() WHERE id=1;
        UPDATE tensor_dev_missions SET status='running' WHERE id=1;
        DO $$ BEGIN
            ASSERT (SELECT COUNT(*) FROM tensor_mission_execution_attempts) = 1;
            ASSERT (SELECT started_at IS NOT NULL FROM tensor_mission_execution_attempts);
            ASSERT (SELECT attempt_id <> claim_token FROM tensor_mission_execution_attempts
                    JOIN tensor_dev_missions ON mission_id=tensor_dev_missions.id);
        END $$;
        UPDATE tensor_dev_missions SET claim_token=gen_random_uuid(), heartbeat_at=clock_timestamp() WHERE id=1;
        DO $$ BEGIN
            ASSERT (SELECT COUNT(*) FROM tensor_mission_execution_attempts) = 2;
            ASSERT (SELECT COUNT(*) FROM tensor_mission_execution_attempts WHERE finished_at IS NULL) = 1;
            ASSERT (SELECT status='superseded' AND end_reason='reclaimed'
                    FROM tensor_mission_execution_attempts WHERE attempt_number=1);
            ASSERT (SELECT source='reclaim' AND status='running'
                    FROM tensor_mission_execution_attempts WHERE attempt_number=2);
        END $$;
        UPDATE tensor_dev_missions SET status='awaiting_acceptance', claim_token=NULL,
            heartbeat_at=clock_timestamp(), budget_used='{"tokens":42}'::jsonb WHERE id=1;
        UPDATE tensor_dev_missions SET status='succeeded', budget_used='{"tokens":99}'::jsonb WHERE id=1;
        DO $$ BEGIN
            ASSERT (SELECT COUNT(*) FROM tensor_mission_execution_attempts WHERE finished_at IS NULL) = 0;
            ASSERT (SELECT status='awaiting_acceptance' AND end_reason='submitted_for_acceptance'
                    AND mission_budget_used->>'tokens'='42'
                    FROM tensor_mission_execution_attempts WHERE attempt_number=2);
            ASSERT (SELECT a.heartbeat_at=m.heartbeat_at FROM tensor_mission_execution_attempts a
                    JOIN tensor_dev_missions m ON a.mission_id=m.id WHERE attempt_number=2);
        END $$;
    """)


@pytest.mark.parametrize("status", ["failed", "stopped", "suspended", "revoked", "orphan", "queued", "awaiting_pr_merge"])
def test_actual_trigger_settles_all_exit_paths(sql, status):
    sql(f"""
        INSERT INTO tensor_dev_missions (organization_id,status,claim_token,heartbeat_at)
            VALUES (1,'claimed',gen_random_uuid(),clock_timestamp());
        UPDATE tensor_dev_missions SET status='{status}', result='{{"stop_condition":"agent_lost"}}'::jsonb WHERE id=1;
        DO $$ BEGIN
            ASSERT (SELECT status='{status}' AND finished_at IS NOT NULL FROM tensor_mission_execution_attempts);
            ASSERT (SELECT COUNT(*) FROM tensor_mission_execution_attempts WHERE finished_at IS NULL) = 0;
        END $$;
    """)


def test_actual_trigger_keeps_legacy_times_unknown_and_migration_is_idempotent(sql):
    sql("""
        ALTER TABLE tensor_dev_missions DISABLE TRIGGER trg_record_mission_execution_attempt;
        INSERT INTO tensor_dev_missions (organization_id,status,claim_token,heartbeat_at)
            VALUES (1,'running',gen_random_uuid(),clock_timestamp()-interval '1 hour');
        INSERT INTO tensor_dev_missions (organization_id,status) VALUES (1,'failed');
        ALTER TABLE tensor_dev_missions ENABLE TRIGGER trg_record_mission_execution_attempt;
    """)
    sql(MIGRATION.read_text())
    sql(MIGRATION.read_text())
    sql("""
        DO $$ BEGIN
            ASSERT (SELECT COUNT(*) FROM tensor_mission_execution_attempts) = 0;
        END $$;
        UPDATE tensor_dev_missions SET heartbeat_at=clock_timestamp() WHERE id=1;
        DO $$ BEGIN
            ASSERT (SELECT COUNT(*) FROM tensor_mission_execution_attempts) = 1;
            ASSERT (SELECT source='legacy_observed' AND claimed_at IS NULL AND started_at IS NULL
                    AND finished_at IS NULL FROM tensor_mission_execution_attempts);
        END $$;
        UPDATE tensor_dev_missions SET status='failed' WHERE id=1;
        DO $$ BEGIN
            ASSERT (SELECT source='legacy_observed' AND claimed_at IS NULL AND started_at IS NULL
                    AND finished_at IS NOT NULL FROM tensor_mission_execution_attempts);
        END $$;
    """)


def test_actual_constraints_protect_settled_records_and_one_active_interval(sql):
    sql("""
        INSERT INTO tensor_dev_missions (organization_id,status,claim_token)
            VALUES (1,'claimed',gen_random_uuid());
        DO $$ DECLARE rejected INTEGER := 0; BEGIN
            BEGIN
                INSERT INTO tensor_mission_execution_attempts (
                    mission_id,organization_id,attempt_number,runner,status,source,observed_at
                ) VALUES (1,1,2,'native','claimed','claim',clock_timestamp());
            EXCEPTION WHEN unique_violation THEN rejected := rejected+1; END;
            BEGIN
                UPDATE tensor_mission_execution_attempts SET worker_id='forged' WHERE mission_id=1;
            EXCEPTION WHEN check_violation THEN rejected := rejected+1; END;
            BEGIN
                DELETE FROM tensor_mission_execution_attempts WHERE mission_id=1;
            EXCEPTION WHEN check_violation THEN rejected := rejected+1; END;
            ASSERT rejected=3;
        END $$;
        UPDATE tensor_dev_missions SET status='stopped' WHERE id=1;
        DO $$ DECLARE rejected BOOLEAN := false; BEGIN
            BEGIN
                UPDATE tensor_mission_execution_attempts SET end_reason='forged' WHERE mission_id=1;
            EXCEPTION WHEN check_violation THEN rejected := true; END;
            ASSERT rejected;
        END $$;
        DELETE FROM tensor_dev_missions WHERE id=1;
        DO $$ BEGIN
            ASSERT (SELECT COUNT(*) FROM tensor_mission_execution_attempts)=0;
        END $$;
    """)


def test_actual_trigger_separates_worker_transfer_and_token_revocation(sql):
    sql("""
        INSERT INTO tensor_dev_missions (organization_id,status,claim_token,claimed_by,claimed_user_id)
            VALUES (1,'claimed',gen_random_uuid(),'worker-a',3);
        UPDATE tensor_dev_missions SET claimed_by='worker-b',claimed_user_id=4 WHERE id=1;
        UPDATE tensor_dev_missions SET claim_token=NULL WHERE id=1;
        DO $$ BEGIN
            ASSERT (SELECT status='superseded' AND end_reason='ownership_changed'
                    FROM tensor_mission_execution_attempts WHERE attempt_number=1);
            ASSERT (SELECT source='ownership_change' AND status='claim_revoked'
                    AND end_reason='claim_revoked' AND finished_at IS NOT NULL
                    FROM tensor_mission_execution_attempts WHERE attempt_number=2);
        END $$;
    """)
