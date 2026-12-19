"""Preserve runner-owned transactions for fixed historical SQL envelopes.

The manifest identifies exact Git blobs, not an alternative ledger checksum.
Only two outer lines are removed; original files and SHA256 records are untouched.
This is deliberately not a general SQL parser.
"""
from __future__ import annotations

import hashlib

LEGACY_ENVELOPES = {
    "097_campaign_plans_superset.sql": "64f7e8a0686f39e8aed046f28c94cc491bc50491",
    "098_capability_deltas.sql": "b3dcb3c98fe882889e795ea8ae13b10d8b52a906",
    "099_z_capability_evidence_postgres.sql": "4532afbc34e5b0e942ff2c8a20bbc976d4af3cd7",
    "103_mission_gradient.sql": "5d175a26e9ff4fa21c29835d5ce1424370f566ff",
    "103_outcome_evaluations.sql": "31c8de5287e3d7bb55b909b5eac400f6521bae88",
    "104_evidence_density_scheduler.sql": "b9484b1754367e955f9fc98f9052a3a99a5c4eeb",
    "105_eval_cohorts.sql": "0a096c80a628a68a5f8785b08ca3fbbc3e08f8ce",
    "105_outcome_evidence_chains.sql": "06afd34a0f016a192fd828db7519439dc29088d8",
    "106_failure_postmortems.sql": "cd4b7c569e997fda89e03372f98b0d056ae3a2f2",
    "111_mission_acceptance_criteria_freeze.sql": "c1d8d7019997271d0467fe4cb4fab39aff73c4c1",
    "113_z_withheld_gates_repair.sql": "75fb2618f81c00036c65d26305edeba188b49a72",
    "114_withheld_closure_binding.sql": "a5399b94899c169ca778698d431e3b09cc67e189",
    "115_audit_readonly_views.sql": "d2f11334f770f80d8528b84e764a21484951155c",
    "115_self_heal_ledger.sql": "64ecf7d9849ff672c3ed25c67dac19dc7f64b6bd",
    "120_negative_knowledge_ledger.sql": "c5c0c41f9db54a87225f54e6ee463f97efd73922",
    "123_agent_health_meter.sql": "ceb790a6e46d8d12950fb7304413e24705db0fd8",
    "123_z_demand_intake_base.sql": "7238376b1c0a30b346d8243e6d7f8bbf6b6c6dbf",
    "124_demand_intake_audit.sql": "6393bcd126f262b282b138b48a8facddc4fed905",
    "125_budget_used_terminal_trigger.sql": "b9c8a91438886100577907a98b253118d1b3fc45",
    "126_simulation_assets.sql": "ac6d1be32417661c1546bc0d9195cbcc628a22b6",
    "128_mission_execution_attempts.sql": "72919e3376e006f7389609ce814afd12e98edaca",
    "129_mission_undeclared_acceptance.sql": "1ebdf3f0763a50cd0114d63f2812b2de7ce5dec3",
    "130_feature_ledger_base.sql": "dc04e2e3aa830fd05129811930afd93913f5f090",
    "133_g_sample_base.sql": "962b017241993af52745dcc7e0c6841132fdf5ec",
}


def _git_blob(raw: bytes) -> str:
    # Git identity only; the migration ledger still uses SHA256.
    return hashlib.sha1(
        f"blob {len(raw)}\0".encode("ascii") + raw, usedforsecurity=False
    ).hexdigest()


def execution_sql(version: str, raw: bytes) -> str:
    sql = raw.decode("utf-8")
    lines = sql.splitlines(keepends=True)
    significant = [
        i for i, line in enumerate(lines)
        if line.strip() and not line.lstrip().startswith("--")
    ]
    first = lines[significant[0]].strip().upper() if significant else ""
    last = lines[significant[-1]].strip().upper() if significant else ""
    if version not in LEGACY_ENVELOPES:
        if first == "BEGIN;" or last == "COMMIT;":
            raise RuntimeError(f"Unreviewed migration transaction envelope: {version}")
        return sql
    if _git_blob(raw) != LEGACY_ENVELOPES[version]:
        raise RuntimeError(f"Historical transaction envelope blob changed: {version}")
    if len(significant) < 3 or first != "BEGIN;" or last != "COMMIT;":
        raise RuntimeError(f"Unexpected historical transaction envelope: {version}")
    outer = {significant[0], significant[-1]}
    return "".join(line for i, line in enumerate(lines) if i not in outer)
