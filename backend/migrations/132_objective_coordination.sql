-- Generic persistent plans and voluntary, leased peer work. No domain evaluator.
ALTER TABLE factory_research_objectives ADD COLUMN IF NOT EXISTS plan_revision INTEGER NOT NULL DEFAULT 0;
ALTER TABLE factory_research_objectives ADD COLUMN IF NOT EXISTS plan JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE factory_research_objectives ADD COLUMN IF NOT EXISTS plan_reviewed_cycle INTEGER NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS factory_objective_plan_revisions (
 objective_id BIGINT NOT NULL REFERENCES factory_research_objectives(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL,
 author_session_id UUID NOT NULL,
 document JSONB NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(objective_id, revision)
);
CREATE TABLE IF NOT EXISTS factory_objective_peer_work (
 id BIGSERIAL PRIMARY KEY,
 objective_id BIGINT NOT NULL REFERENCES factory_research_objectives(id) ON DELETE CASCADE,
 client_key UUID NOT NULL,
 requester_session_id UUID NOT NULL,
 recipient_session_id UUID,
 claimant_session_id UUID,
 question TEXT NOT NULL,
 expected_evidence TEXT NOT NULL,
 source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
 status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','working','submitted','accepted','cancelled')),
 lease_until TIMESTAMPTZ,
 submission JSONB NOT NULL DEFAULT '{}'::jsonb,
 history JSONB NOT NULL DEFAULT '[]'::jsonb,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 UNIQUE(objective_id, client_key)
);
