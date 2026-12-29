"""Distinguish a missing mission from an incomplete descending ledger scan."""


class LedgerScanIncomplete(RuntimeError):
    """The bounded scan cannot establish that a linked mission is absent."""


def scan_coverage(total, scanned):
    """Record validated page coverage, independent of linked-row counts."""
    if (type(total) is not int or type(scanned) is not int
            or not 0 <= scanned <= total):
        raise ValueError("invalid mission ledger coverage")
    return {"total": total, "scanned": scanned}


def require_complete_for_absence(coverage):
    """A negative lookup requires complete coverage; unknown is not absent."""
    if not isinstance(coverage, dict):
        raise LedgerScanIncomplete("mission ledger coverage unavailable")
    try:
        validated = scan_coverage(coverage.get("total"), coverage.get("scanned"))
    except ValueError:
        raise LedgerScanIncomplete("mission ledger coverage invalid") from None
    if validated["scanned"] != validated["total"]:
        raise LedgerScanIncomplete("mission ledger scan limit reached (%d/%d rows)"
                                   % (validated["scanned"], validated["total"]))
