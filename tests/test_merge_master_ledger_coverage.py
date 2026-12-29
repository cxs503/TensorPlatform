import pytest

from tools.merge_master.ledger_coverage import (
    LedgerScanIncomplete, require_complete_for_absence, scan_coverage,
)


@pytest.mark.parametrize("total,scanned", [(0, 0), (1600, 1600), (1601, 1601)])
def test_complete_scan_can_establish_absence(total, scanned):
    require_complete_for_absence(scan_coverage(total, scanned))


@pytest.mark.parametrize("total,scanned", [(1601, 1600), (100000, 1600), (1, 0)])
def test_bounded_prefix_cannot_establish_absence(total, scanned):
    with pytest.raises(LedgerScanIncomplete, match=f"{scanned}/{total} rows"):
        require_complete_for_absence(scan_coverage(total, scanned))


@pytest.mark.parametrize("coverage", [None, {}, {"total": True, "scanned": 1},
                                      {"total": 1, "scanned": 2}])
def test_unknown_or_malformed_coverage_is_not_absence(coverage):
    with pytest.raises(LedgerScanIncomplete):
        require_complete_for_absence(coverage)
