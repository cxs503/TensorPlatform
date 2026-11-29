# Agent autonomy harness contribution packet

**Decision class:** R2. Maintainer approval is required before merge or release. This branch is review material only; it has not been merged or deployed.

## Goal and repository fit

Add reusable platform machinery so long-running agent work survives individual task failures, records evidence instead of treating task completion as goal completion, coordinates independent reviews, preserves resident memory, and supports bounded automatic acceptance. The work belongs in TensorPlatform's agent/runtime and task-control infrastructure. Domain rules and scientific qualification remain external, versioned adapters; a missing domain evaluator must remain visible and cannot be treated as a passing result.

## Contracts affected

- Versioned research work-package and experiment-adapter registries, loaded from operator-supplied configuration (`TP_RESEARCH_WORK_PACKAGES_CONFIG`, `TP_RESEARCH_RUNTIME_POLICY_CONFIG`, and `TP_EXPERIMENT_ADAPTERS_CONFIG`). Example files contain no machine paths or domain thresholds.
- Durable objective and peer-coordination API/schema, mounted by the isolated resident app.
- Public mission-attempt history remains the upstream v1 contract; worker claim credentials are not exposed.
- Model capability catalog describes route kinds only. Provider credentials remain deployment environment variables.
- Host execution policy is disabled in the committed template and requires operator configuration.

## Change overview

The branch integrates the local objective scheduler and bounded retry/backoff rules, coordination plans and peer challenges, resident soul and working memory, evidence-gated delivery review, CRSI orchestration around operator-owned adapters, isolated application entrypoint, model capability routing, and mission report archival. Upstream mission supervision and attempt history are retained from `origin/main`; duplicate migrations and old UI implementations were not re-added. Site-specific deployment manifests, runtime state, task transcripts, uploaded reports, API endpoints, and experiment paths are excluded.

## Evidence

- `git diff --cached --check`: passed.
- Focused test command:

  ```sh
  PYTHONPATH=. python -m pytest -q tests/factory/test_auto_acceptance.py tests/factory/test_crsi.py tests/factory/test_execution_authority.py tests/factory/test_memory_continuity.py tests/factory/test_mission_reports.py tests/factory/test_objective_coordination.py tests/factory/test_research_objectives.py tests/factory/test_research_worker.py tests/factory/test_resident_soul.py tests/factory/test_codex_daemon.py tests/factory/test_kunlun_access.py tests/factory/test_agent_control_plane.py tests/factory/test_mission_acceptance_contract.py tests/factory/test_model_bridge.py tests/factory/test_peer_discussion.py tests/factory/test_inference_boundary.py tests/factory/test_schema_migrations.py
  ```
- Python AST syntax validation: 60 changed Python modules passed.
- Frontend: `npm run build --prefix frontend-factory` passed (Vite transformed 1,704 modules); Sass legacy API deprecation warnings remain.
- Focused runtime/integration suite: 156 passed in 20.54 seconds across objective continuity, peer coordination, execution authority, memory, automatic acceptance, model routing, mission contracts, migrations, and CRSI adapter tests. Two regressions found during staging were fixed: a missing final evaluator no longer blocks executable objective work, and a hybrid model configuration passes the selected GPT model into Codex availability checks.
- No production deployment, full repository suite, independent human review, or domain/scientific validation is claimed.

## Provenance and rights

- Source base: [TensorPlatform commit 1fe1a8b](https://github.com/cxs503/TensorPlatform/commit/1fe1a8b8fb4595184353e39cc07e2fd2cd684d95).
- Producer: Codex; exact model ID and work-package/run ID are unavailable and are not inferred.
- Accountable human maintainer: cxs503, per repository metadata.
- Upstream MIT license retained. No third-party assets or dependencies were added by this contribution. No human DCO, consent, or legal approval is asserted.
