"""Cross-node same-quantity multi-value conflict arbiter.

Matures the platform's handling of "the same physical quantity computed to
several different values" from a hidden risk into a queryable, graded,
accountable ledger:

  1. extract  (quantity, value, unit, condition, mission_id, sha256, line)
     from tensor_reports.markdown tables and artifacts/*.json — numbers come
     from files, never from hand transcription, each with a line fingerprint;
  2. normalize units via a self-contained SI-prefix + nautical-unit registry
     (rad/deg, kn/m/s, kgf/N, km, %, ...);
  3. tag measurement-context conditions (scale / appendage / propulsion /
     sea-state axes) via an external YAML vocabulary;
  4. grade conflicts (contradiction / suspected / caliber_difference) by
     declared precision and source evidence level, with mutual arbitration;
  5. emit a cross-node conflict ledger + arbitration suggestions for
     acceptance gates and the capability ledger.

Zero domain semantics: all domain vocabulary lives in
``config/conflict_arbiter/*.yaml`` and is injected at runtime.
"""

from .extractor import (
    QuantityRecord,
    extract_json,
    extract_markdown,
    scan_directory,
    scan_report_file,
    sha256_file,
)
from .units import NormalizedUnit, normalize, unit_from_key_suffix
from .vocab import (
    canonicalize_quantity,
    load_condition_vocab,
    load_quantity_aliases,
)
from .classifier import (
    ConflictLedger,
    ConflictPair,
    build_ledger,
    classify_pair,
)

__all__ = [
    "QuantityRecord",
    "NormalizedUnit",
    "ConflictLedger",
    "ConflictPair",
    "extract_json",
    "extract_markdown",
    "scan_directory",
    "scan_report_file",
    "sha256_file",
    "normalize",
    "unit_from_key_suffix",
    "canonicalize_quantity",
    "load_condition_vocab",
    "load_quantity_aliases",
    "build_ledger",
    "classify_pair",
]
