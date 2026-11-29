-- Durable goals outlive individual task attempts and reviews.
CREATE TABLE IF NOT EXISTS factory_research_objectives (
 id BIGSERIAL PRIMARY KEY,
 organization_id BIGINT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
 root_mission_id BIGINT NOT NULL REFERENCES tensor_dev_missions(id) ON DELETE CASCADE,
 package_id TEXT NOT NULL,
 state TEXT NOT NULL DEFAULT 'active' CHECK (state IN ('active','waiting_budget','blocked','resolved','stopped')),
 current_mission_id BIGINT REFERENCES tensor_dev_missions(id) ON DELETE SET NULL,
 cycles INTEGER NOT NULL DEFAULT 0,
 last_decision JSONB NOT NULL DEFAULT '{}'::jsonb,
 next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 UNIQUE(organization_id,root_mission_id,package_id)
);
