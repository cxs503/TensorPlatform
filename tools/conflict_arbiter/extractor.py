"""Extractor: pull (quantity, value, unit, condition, mission_id, sha256, line)
records from tensor_reports.markdown tables and artifacts/*.json.

Every number is read from the source file (never transcribed by hand) and
carries a line-number fingerprint (``line`` = 1-based line in the source file
where the value appears).  Two extraction channels:

  * ``extract_markdown``  — parse ``| ... |`` tables in report markdown;
    a row is a quantity record when it contains a numeric cell and a
    recognizable unit cell (or a unit suffix inside the numeric cell).
  * ``extract_json``      — recursive walk of JSON documents; a ``(key, value)``
    pair with a numeric value becomes a record; the unit is recovered from the
    key's trailing suffix (``speed_ms`` -> ``m/s``) or from a sibling
    ``"unit"``/``"units"`` field.

Both channels emit the same ``QuantityRecord`` dataclass so downstream
normalization / classification is channel-agnostic.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .units import normalize, unit_from_key_suffix, canonical_quantity_name

# ---------------------------------------------------------------------------
# record model
# ---------------------------------------------------------------------------

_NUM_RE = re.compile(
    r"^\s*(?P<num>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*"
    r"(?P<unit>[A-Za-zμ°%‰/]+)?\s*$"
)
_NUM_IN_CELL_RE = re.compile(
    r"(?P<num>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"(?P<unit>[A-Za-zμ°%‰/]+)?"
)


@dataclass
class QuantityRecord:
    """One extracted (quantity, value, unit) tuple with provenance."""
    quantity: str            # canonical-ish quantity name (raw, pre-alias)
    value: float             # numeric value as read from file
    unit: str                # raw unit string ("" = dimensionless)
    condition: str           # condition tag ("" = none detected)
    mission_id: str          # mission id from the report/artifact
    source: str              # source file path (relative)
    source_sha256: str       # sha256 of the source file
    line: int                # 1-based line number in source file
    channel: str             # "markdown" | "json"
    declared_precision: str  # precision claim if present ("" = none)
    evidence_level: str      # "REAL" | "MOCK" | "STUB" | "WITHHELD" | "UNKNOWN"
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "quantity": self.quantity,
            "value": self.value,
            "unit": self.unit,
            "condition": self.condition,
            "mission_id": self.mission_id,
            "source": self.source,
            "source_sha256": self.source_sha256,
            "line": self.line,
            "channel": self.channel,
            "declared_precision": self.declared_precision,
            "evidence_level": self.evidence_level,
            "extra": self.extra,
        }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# markdown table extraction
# ---------------------------------------------------------------------------

def _split_table_row(line: str) -> List[str]:
    """Split a markdown table row into cells (strip pipes/whitespace)."""
    line = line.strip()
    if not line.startswith("|"):
        line = "|" + line
    if not line.endswith("|"):
        line = line + "|"
    cells = [c.strip() for c in line.split("|")[1:-1]]
    return cells


def _is_separator_row(cells: List[str]) -> bool:
    """True for '---' style separator rows."""
    return all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c)


def _parse_number_cell(cell: str) -> Optional[Tuple[float, str]]:
    """Return (value, unit) if the cell is a number (possibly with unit)."""
    m = _NUM_RE.match(cell)
    if m:
        return float(m.group("num")), (m.group("unit") or "")
    return None


def _detect_condition(text: str, vocab: Dict[str, List[str]]) -> str:
    """Scan a row/table for condition-tag vocabulary hits (first match wins)."""
    for tag, aliases in vocab.items():
        for a in aliases:
            if a and a in text:
                return tag
    return ""


def extract_markdown(
    markdown: str,
    *,
    mission_id: str,
    source: str,
    source_sha256: str,
    base_line: int = 1,
    condition_vocab: Optional[Dict[str, List[str]]] = None,
) -> List[QuantityRecord]:
    """Extract quantity records from a markdown document's tables.

    ``base_line`` is the 1-based line offset of ``markdown`` inside the source
    file (so ``record.line`` points at the real file line).
    """
    records: List[QuantityRecord] = []
    lines = markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip().startswith("|"):
            i += 1
            continue
        # collect a table block
        block: List[Tuple[int, str]] = []
        j = i
        while j < len(lines) and lines[j].strip().startswith("|"):
            block.append((j, lines[j]))
            j += 1
        if len(block) < 2:
            i = j
            continue
        header_cells = _split_table_row(block[0][1])
        if _is_separator_row(header_cells):
            i = j
            continue
        # find column roles
        n_cols = len(header_cells)
        # row-index columns (headers like '#', '序号', 'No.', 'index') are
        # enumeration, not quantities — skip them
        idx_cols = {
            ci for ci, hc in enumerate(header_cells)
            if hc.strip().lower() in ("#", "no", "no.", "序号", "index", "idx", "n")
        }
        # unit column: header contains 'unit'/'单位'/'说明' with unit-ish content
        unit_col: Optional[int] = None
        qty_col: Optional[int] = None
        for ci, hc in enumerate(header_cells):
            hl = hc.lower()
            if "unit" in hl or "单位" in hl:
                unit_col = ci
            if "quantity" in hl or "量" in hl or "指标" in hl or "metric" in hl or "项" in hl:
                qty_col = ci
        # data rows
        for (row_idx, row_line) in block[1:]:
            cells = _split_table_row(row_line)
            if _is_separator_row(cells):
                continue
            if len(cells) < 2:
                continue
            # find a numeric cell (skip row-index columns)
            for ci, cell in enumerate(cells):
                if ci in idx_cols:
                    continue
                parsed = _parse_number_cell(cell)
                if parsed is None:
                    continue
                val, unit_in_cell = parsed
                # quantity name: qty_col if set, else the cell before the number
                if qty_col is not None and qty_col < len(cells):
                    qname = cells[qty_col]
                elif ci > 0:
                    qname = cells[ci - 1]
                else:
                    qname = header_cells[ci] if ci < len(header_cells) else ""
                # unit: unit_col if set, else unit in the numeric cell
                if unit_col is not None and unit_col < len(cells):
                    unit = cells[unit_col]
                else:
                    unit = unit_in_cell
                # skip pure-text quantity cells (no signal)
                if not qname or qname in ("", "-", "—"):
                    continue
                # condition: scan the whole row
                cond = _detect_condition(" ".join(cells), condition_vocab or {})
                # declared precision: look for '±' or '≤'/'<=' in the row
                prec = ""
                for c in cells:
                    pm = re.search(r"[±]\s*([0-9.eE+-]+)", c)
                    if pm:
                        prec = pm.group(1)
                        break
                    lm = re.search(r"[≤<]=\s*([0-9.eE+-]+)", c)
                    if lm:
                        prec = lm.group(1)
                        break
                records.append(
                    QuantityRecord(
                        quantity=qname,
                        value=val,
                        unit=unit,
                        condition=cond,
                        mission_id=mission_id,
                        source=source,
                        source_sha256=source_sha256,
                        line=base_line + row_idx,
                        channel="markdown",
                        declared_precision=prec,
                        evidence_level="UNKNOWN",
                    )
                )
                # one record per row (first numeric cell wins)
                break
        i = j
    return records


# ---------------------------------------------------------------------------
# JSON extraction
# ---------------------------------------------------------------------------

_NOISE_KEY_RE = re.compile(r"^[A-Z_]{2,}$")   # all-caps status labels
_MATH_KEY_RE = re.compile(r"[+*/^=<>]")


# generic non-quantity keys (identifiers / non-physical counts) — these are
# platform-internal labels, not physical quantities
_NON_QUANTITY_KEYS = {
    "mission_id", "id", "index", "idx", "n", "no", "num",
    "chars", "tokens", "token", "iter", "iteration", "status",
    "name", "label", "key", "type", "category", "case", "case_id",
}


def _is_noise_key(k: str) -> bool:
    """True for keys that are not physical-quantity names.

    Skips all-caps status labels (``CONSISTENT``, ``PARTIAL``, ``PASS``),
    mathematical expressions (``1+k``), single-character noise, and generic
    platform-internal labels (``mission_id``, ``index``, ``chars``, ...).
    """
    if not k or len(k) < 2:
        return True
    if _NOISE_KEY_RE.match(k):
        return True
    if _MATH_KEY_RE.search(k):
        return True
    if k.lower() in _NON_QUANTITY_KEYS:
        return True
    return False


def _walk_json(
    obj: Any,
    *,
    path: str,
    mission_id: str,
    source: str,
    source_sha256: str,
    line: int,
    condition_vocab: Optional[Dict[str, List[str]]],
    records: List[QuantityRecord],
    _depth: int = 0,
) -> None:
    """Recursively walk a JSON object, emitting numeric (key, value) records."""
    if _depth > 12:
        return
    if isinstance(obj, dict):
        # look for a sibling "unit"/"units" field
        sibling_unit = None
        for k in ("unit", "units", "unit_label"):
            if k in obj and isinstance(obj[k], str):
                sibling_unit = obj[k]
                break
        for k, v in obj.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                # skip non-quantity keys: all-caps status labels, math
                # expressions, single-char noise
                if _is_noise_key(k):
                    continue
                unit = unit_from_key_suffix(k) or sibling_unit or ""
                qname = canonical_quantity_name(k)
                cond = _detect_condition(k, condition_vocab or {})
                records.append(
                    QuantityRecord(
                        quantity=qname,
                        value=float(v),
                        unit=unit,
                        condition=cond,
                        mission_id=mission_id,
                        source=source,
                        source_sha256=source_sha256,
                        line=line,
                        channel="json",
                        declared_precision="",
                        evidence_level="UNKNOWN",
                        extra={"json_path": path + "/" + k},
                    )
                )
            elif isinstance(v, (dict, list)):
                _walk_json(
                    v,
                    path=path + "/" + k,
                    mission_id=mission_id,
                    source=source,
                    source_sha256=source_sha256,
                    line=line,
                    condition_vocab=condition_vocab,
                    records=records,
                    _depth=_depth + 1,
                )
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _walk_json(
                item,
                path=path + f"[{idx}]",
                mission_id=mission_id,
                source=source,
                source_sha256=source_sha256,
                line=line,
                condition_vocab=condition_vocab,
                records=records,
                _depth=_depth + 1,
            )


def extract_json(
    data: Any,
    *,
    mission_id: str,
    source: str,
    source_sha256: str,
    line: int = 1,
    condition_vocab: Optional[Dict[str, List[str]]] = None,
) -> List[QuantityRecord]:
    """Extract quantity records from a parsed JSON document."""
    records: List[QuantityRecord] = []
    _walk_json(
        data,
        path="$",
        mission_id=mission_id,
        source=source,
        source_sha256=source_sha256,
        line=line,
        condition_vocab=condition_vocab,
        records=records,
    )
    return records


# ---------------------------------------------------------------------------
# top-level scan
# ---------------------------------------------------------------------------

def _mission_id_from_report(report: Dict[str, Any], fallback: str = "") -> str:
    """Best-effort mission id from a report dict (fallback = file stem)."""
    for k in ("mission_id", "mission", "id"):
        if k in report and report[k] is not None:
            return str(report[k])
    return fallback


def scan_report_file(
    path: Path,
    *,
    condition_vocab: Optional[Dict[str, List[str]]] = None,
) -> List[QuantityRecord]:
    """Scan one report JSON (with ``markdown`` field) or one artifact JSON."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError):
        return []
    sha = sha256_file(path)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    records: List[QuantityRecord] = []
    fallback = path.stem
    mission = _mission_id_from_report(data, fallback) if isinstance(data, dict) else fallback
    # channel 1: markdown field
    if isinstance(data, dict) and "markdown" in data and isinstance(data["markdown"], str):
        md = data["markdown"]
        # find the line where markdown starts (for line fingerprint)
        md_start = 0
        # crude: search for the markdown key in the raw text
        m = re.search(r'"markdown"\s*:\s*"', text)
        if m:
            # count newlines before the markdown value start
            md_start = text[: m.end()].count("\n") + 1
        records.extend(
            extract_markdown(
                md,
                mission_id=mission,
                source=str(path),
                source_sha256=sha,
                base_line=md_start,
                condition_vocab=condition_vocab,
            )
        )
    # channel 2: whole JSON as artifact
    records.extend(
        extract_json(
            data,
            mission_id=mission,
            source=str(path),
            source_sha256=sha,
            line=1,
            condition_vocab=condition_vocab,
        )
    )
    return records


def scan_directory(
    root: Path,
    *,
    globs: Iterable[str] = ("*.json",),
    condition_vocab: Optional[Dict[str, List[str]]] = None,
    exclude_dirs: Iterable[str] = (),
) -> List[QuantityRecord]:
    """Scan a directory tree for report/artifact JSONs.

    ``exclude_dirs`` are relative directory names (e.g. ``"conflict_arbiter"``)
    whose contents are skipped — prevents the arbiter's own output from being
    re-ingested as input (feedback-loop guard).
    """
    records: List[QuantityRecord] = []
    excl = set(exclude_dirs)
    for g in globs:
        for p in sorted(root.rglob(g)):
            if p.is_symlink():
                continue
            # skip files under an excluded directory
            rel_parts = p.relative_to(root).parts
            if any(part in excl for part in rel_parts[:-1]):
                continue
            records.extend(scan_report_file(p, condition_vocab=condition_vocab))
    return records
