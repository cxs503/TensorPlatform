"""Conservative parsing of auxiliary test-report summary counts."""
import re

# Do not let a grouped count such as 1,000 failed become 000 failed.
# Match the complete count before removing separators; allow common case variants.
_COUNT = r"(?<![\w,])([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\s+"
_PASSED = re.compile(_COUNT + r"passed\b", re.I)
_FAILED = re.compile(_COUNT + r"failed\b", re.I)
_ERRORS = re.compile(_COUNT + r"errors?\b", re.I)


def report_counts(text):
    """Return first passed count and maximum observed failed/error counts.

    These are auxiliary vetoes only, not a replacement for exact-head CI.
    """
    def counts(pattern):
        return [int(match.group(1).replace(",", ""))
                for match in pattern.finditer(text or "")]

    passed = counts(_PASSED)
    return (passed[0] if passed else None,
            max(counts(_FAILED), default=None),
            max(counts(_ERRORS), default=None))
