"""Read-only check of commit identity in independently sourced acceptance.

This is a migration/preflight helper, not an approval source or a merge
executor. The caller must obtain the approved pair from the actual immutable
approval record, never populate it from the current GitHub PR. A matching
pair does not establish reviewer independence, CI success or authorization.
"""
from __future__ import annotations

import re
from typing import Any

_SHA = re.compile(r"[0-9a-f]{40}")


def _valid_sha(value: Any) -> bool:
    return (isinstance(value, str) and _SHA.fullmatch(value) is not None
            and value != "0" * 40)


def acceptance_binding_problems(*, current_base_sha: Any, current_head_sha: Any,
                                approved_base_sha: Any = None,
                                approved_head_sha: Any = None) -> tuple[str, ...]:
    """Return stable diagnostic codes; empty means only both SHAs match.

    Missing, malformed, abbreviated, and stale pins are never equivalent to
    a verified pin. Do not include unvalidated values in audit output.
    """
    problems = []
    for label, current, approved in (
        ("base", current_base_sha, approved_base_sha),
        ("head", current_head_sha, approved_head_sha),
    ):
        if not _valid_sha(current):
            problems.append(f"current_{label}_sha_invalid")
        if approved is None or approved == "":
            problems.append(f"approved_{label}_sha_missing")
        elif not _valid_sha(approved):
            problems.append(f"approved_{label}_sha_invalid")
        elif _valid_sha(current) and current != approved:
            problems.append(f"approved_{label}_sha_mismatch")
    return tuple(problems)
