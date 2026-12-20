"""Bounded, restart-safe traversal of a live merge queue."""
from bisect import bisect_right


def select_window(items, cap, cursor=None):
    """Return the next window and its last key without dropping unseen PRs.

    Keys are stable across provider ordering changes. If the previous key
    disappeared (e.g. merged), resume at its lexical successor. A cursor is
    only a scheduling hint, never evidence of acceptance or a merge.
    """
    ordered = sorted(items, key=lambda pr: pr.key)
    if not ordered or cap <= 0:
        return [], cursor
    keys = [pr.key for pr in ordered]
    start = bisect_right(keys, cursor) % len(keys) if isinstance(cursor, str) else 0
    rotated = ordered[start:] + ordered[:start]
    window = rotated[:cap]
    return window, window[-1].key
