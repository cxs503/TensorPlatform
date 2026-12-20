"""Shared routing contract. Only the factory can authorize registered residents."""
from uuid import UUID


def resident_binding(criteria):
    positions = [i for i, row in enumerate(criteria or []) if "resident_binding" in row]
    if not positions:
        return None
    if positions != [0]:
        raise ValueError("resident_binding must occur once on the first criterion")
    pair = criteria[0]["resident_binding"]
    if not isinstance(pair, dict) or set(pair) != {"executor", "verifier"}:
        raise ValueError("two resident assignments required")
    for name, item in pair.items():
        if (not isinstance(item, dict) or set(item) != {"agent_session_id", "worker_role", "model"}
                or any(not isinstance(v, str) or not v.strip() or v != v.strip()
                       for v in item.values())
                or str(UUID(item["agent_session_id"])) != item["agent_session_id"]
                or not 2 <= len(item["model"]) <= 64):
            raise ValueError("invalid resident assignment")
        roles = ("platform", "data", "models", "applications", "infrastructure", "strategy")
        if item["worker_role"] not in (("verifier",) if name == "verifier" else roles):
            raise ValueError("invalid resident role")
    if pair["executor"]["agent_session_id"] == pair["verifier"]["agent_session_id"]:
        raise ValueError("distinct resident sessions required")
    return {name: dict(item) for name, item in pair.items()}
