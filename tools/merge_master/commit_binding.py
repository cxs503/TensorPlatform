"""Compare declared mission evidence commits without inventing approval evidence."""
import re


def declared_sha(value):
    """None means absent; empty string means supplied but invalid."""
    if value is None or value == "":
        return None
    if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{40}", value) and value != "0" * 40:
        return value.lower()
    return ""


def binding_status(declared, current):
    """Return a diagnostic, never treat missing declarations as matching."""
    if declared is None:
        return "missing"
    if not declared:
        return "invalid"
    current = declared_sha(current)
    if not current:
        return "current_unavailable"
    return "matched" if declared == current else "mismatch"
