#!/usr/bin/env python3
"""Run the conflict arbiter on real data and produce a ledger + figures."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from tools.conflict_arbiter import (
    build_ledger,
    load_condition_vocab,
    load_quantity_aliases,
    scan_report_file,
)

ROOT = Path.cwd()
REPORTS_DIR = ROOT / "tensor_reports"
ARTIFACTS_DIR = ROOT / "artifacts"
OUT_DIR = ROOT / "artifacts" / "conflict_arbiter"
OUT_DIR.mkdir(parents=True, exist_ok=True)

COND_VOCAB = load_condition_vocab()
ALIAS_MAP = load_quantity_aliases()

# 1. Scan all reports
all_records = []
for p in sorted(REPORTS_DIR.glob("*_report.json")):
    recs = scan_report_file(p, condition_vocab=COND_VOCAB)
    all_records.extend(recs)

# 2. Scan artifacts/*.json
for p in sorted(ARTIFACTS_DIR.glob("*.json")):
    recs = scan_report_file(p, condition_vocab=COND_VOCAB)
    all_records.extend(recs)

print(f"Total records extracted: {len(all_records)}")

# 3. Build ledger
ledger = build_ledger(all_records, alias_map=ALIAS_MAP, generated_at="real_run")

# 4. Save ledger
with open(OUT_DIR / "ledger.json", "w") as fh:
    json.dump(ledger.to_dict(), fh, indent=2, ensure_ascii=False)

print(f"Conflicts found: {len(ledger.conflicts)}")
print(f"By grade: {ledger.by_grade}")

# 5. Top 20 conflicts by rel_diff
top20 = sorted(ledger.conflicts, key=lambda c: -c.rel_diff)[:20]
with open(OUT_DIR / "top20_conflicts.json", "w") as fh:
    json.dump([c.to_dict() for c in top20], fh, indent=2, ensure_ascii=False)

print("Top 20 conflicts saved to artifacts/conflict_arbiter/top20_conflicts.json")
