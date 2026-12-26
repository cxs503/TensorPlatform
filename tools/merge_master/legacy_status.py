"""Validate GitHub combined commit-status evidence without crediting green tests."""
import re


def legacy_status_blockers(responses, sha):
    """Return blocking check-shaped evidence from paginated combined statuses.

    Empty status contexts are valid (Actions checks are evaluated separately).
    A status success never supplies a green workflow/job or test receipt.
    """
    def block(reason):
        return [{"name": "legacy-status-evidence", "head_sha": sha,
                 "status": "completed", "conclusion": "failure", "error": reason}]

    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha) or sha == "0" * 40:
        return block("invalid_status_sha")
    total = aggregate = None
    seen = set()
    states = []
    for page, response in enumerate(responses, 1):
        if page > 100:
            return block("status_page_limit")
        if not isinstance(response, dict) or response.get("status") != 200:
            return block("combined_status_unavailable")
        body = response.get("json")
        if not isinstance(body, dict) or body.get("sha") != sha:
            return block("invalid_combined_status_identity")
        count, state, batch = body.get("total_count"), body.get("state"), body.get("statuses")
        if (type(count) is not int or count < 0 or state not in ("success", "pending", "failure")
                or not isinstance(batch, list) or len(batch) > 100):
            return block("invalid_combined_status_response")
        if total is not None and (total != count or aggregate != state):
            return block("combined_status_changed_during_pagination")
        total, aggregate = count, state
        for item in batch:
            if not isinstance(item, dict):
                return block("invalid_status_context")
            context, value = item.get("context"), item.get("state")
            if (not isinstance(context, str) or not context.strip()
                    or value not in ("success", "pending", "failure", "error")):
                return block("invalid_status_context")
            key = context.casefold()
            if key in seen:
                return block("duplicate_status_context")
            seen.add(key)
            states.append(value)
        if len(seen) > total:
            return block("inconsistent_combined_status_count")
        if len(seen) == total:
            expected = ("failure" if any(s in ("failure", "error") for s in states)
                        else "pending" if not states or "pending" in states else "success")
            if aggregate != expected:
                return block("inconsistent_combined_status_state")
            if states and expected != "success":
                return block("combined_status_not_successful:" + expected)
            return []
        if len(batch) < 100:
            return block("incomplete_combined_status_page")
    return block("incomplete_combined_status_snapshot")
