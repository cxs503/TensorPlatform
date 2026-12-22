"""Static extraction of mission-status write sites -> explicit table provenance.

Scans the lifecycle code for every ``UPDATE tensor_dev_missions SET status = ...``
write site, infers the ``(src, dst)`` edge, and reports which contract edge each
site maps to.

C4 (table completeness): coverage = (write sites whose inferred (src,dst)
intersects the contract edge set) / (total mission-table write sites).
Target >= 0.95.

Inference is *statement-scoped* (a site's src comes only from its own SQL
statement's WHERE clause plus the precondition guards that immediately precede
it) so that sibling statements on other tables in the same function cannot
pollute the inference.  dst resolution traces SQL bind dicts
(``{"st": new_status}``) to the Python assignment, treats client-input binds
(``body.status``) as "any vocabulary status" (validated upstream), and recognises
contract-decision-driven binds (``assert_reopen`` -> reopened,
``plan_release`` -> queued).  Over-approximating on purpose: a site is never
*under*-covered.

Zero domain semantics: only the generic status vocabulary is used.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND = REPO_ROOT / "backend"

SCAN_FILES = [
    "api/tensor_mission_lifecycle.py",
    "api/tensor_missions.py",
]
MISSION_TABLE = "tensor_dev_missions"

SET_LITERAL = re.compile(r"SET\s+status\s*=\s*'([a-z_]+)'")
SET_VAR = re.compile(r"SET\s+status\s*=\s*:(\w+)")
UPDATE_TABLE = re.compile(r"UPDATE\s+([a-z_]+)")
PRE_TUPLE = re.compile(r'(?:row\["status"\]|\bstatus)\s+(?:not\s+in|in)\s*\(([^)]*)\)')
PRE_SINGLE = re.compile(r'(?:row\["status"\]|\bstatus)\s*(?:==|!=)\s*"([a-z_]+)"')
WHERE_EQ = re.compile(r"status\s*=\s*'([a-z_]+)'")
WHERE_IN = re.compile(r"status\s+IN\s*\(([^)]*)\)", re.IGNORECASE)
ASSIGN_LIT = re.compile(r"(\w+)\s*=\s*[\"']([a-z_]+)[\"']")
BIND = re.compile(r"[\"'](\w+)[\"']\s*:\s*([\w.]+)")
CLIENT_INPUT = re.compile(r"body\.\w+|request\.\w+")
LIT = re.compile(r"[\"']([a-z_]+)[\"']")


def _functions(text: str) -> list[tuple[str, int, int]]:
    lines = text.splitlines()
    funcs: list[tuple[str, int, int]] = []
    cur = None
    for i, ln in enumerate(lines, 1):
        m = re.match(r"^(async\s+)?def\s+(\w+)", ln)
        if m:
            if cur:
                funcs.append((cur[0], cur[1], i - 1))
            cur = (m.group(2), i)
    if cur:
        funcs.append((cur[0], cur[1], len(lines)))
    return funcs


def _span_for(funcs, line: int, nlines: int):
    for name, s, e in funcs:
        if s <= line <= e:
            return name, s, e
    return None, max(1, line - 60), min(nlines, line + 10)


def _stmt_span(lines: list[str], i: int) -> tuple[int, int]:
    """(start, end) 1-based line span of the SQL statement containing line i.

    The end extends past the closing quote to include the bind-dict argument
    (the dict argument of db.execute) so bind tracing sees it.
    """
    start = i
    for j in range(i - 1, max(0, i - 15), -1):
        if "text(" in lines[j] or "UPDATE" in lines[j]:
            start = j + 1
            break
    end = i
    closed = False
    for j in range(i, min(len(lines), i + 45)):
        if not closed:
            if '"""' in lines[j] or (lines[j].strip().endswith('")') and "text(" not in lines[j]):
                closed = True
                end = j + 1
        else:
            # after the closing quote: include the bind dict until the call closes
            if re.search(r"\)\s*\)?\s*(\.mappings|\)|$)", lines[j]) or lines[j].strip().startswith(")"):
                end = j + 1
                break
            end = j + 1
    return start, end


def _lits(body: str) -> set[str]:
    return {m.group(1) for m in LIT.finditer(body)}


def extract_sites(rel: str) -> list[dict[str, Any]]:
    path = BACKEND / rel
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    n = len(lines)
    funcs = _functions(text)
    sites: list[dict[str, Any]] = []

    for i, ln in enumerate(lines, 1):
        m_lit = SET_LITERAL.search(ln)
        m_var = SET_VAR.search(ln)
        if not m_lit and not m_var:
            continue
        table = None
        for j in range(i - 1, max(0, i - 12), -1):
            tm = UPDATE_TABLE.search(lines[j])
            if tm:
                table = tm.group(1)
                break
        if table != MISSION_TABLE:
            continue

        fname, fstart, fend = _span_for(funcs, i, n)
        sstart, send = _stmt_span(lines, i)
        stmt = "\n".join(lines[sstart - 1:send])
        # preconditions: function lines from fstart up to the statement start
        pre = "\n".join(lines[fstart - 1:sstart - 1])

        # ---- dst
        dst = m_lit.group(1) if m_lit else None
        var = m_var.group(1) if m_var else None
        dst_set: set[str] = set()
        if dst:
            dst_set.add(dst)
        if var:
            # trace bind dict {"var": pythonvar}
            pyvars = {var}
            for bm in BIND.finditer(stmt):
                if bm.group(1) == var:
                    pyvars.add(bm.group(2))
            block = "\n".join(lines[fstart - 1:fend])
            for pv in list(pyvars):
                for am in ASSIGN_LIT.finditer(block):
                    if am.group(1) == pv:
                        dst_set.add(am.group(2))
            if CLIENT_INPUT.search(stmt) and any(
                    bm.group(1) == var and CLIENT_INPUT.search(bm.group(2))
                    for bm in BIND.finditer(stmt)):
                dst_set = None  # client-input: any vocabulary status
            if "assert_reopen" in block:
                dst_set = (dst_set or set()) | {"reopened"}
            if "plan_release" in block:
                dst_set = (dst_set or set()) | {"queued"}
        if dst_set is None:
            dst_is_client = True
        else:
            dst_is_client = False
            if not dst_set:
                dst_set = {"<unresolved>"}

        # ---- src (statement-scoped WHERE + preceding preconditions)
        src_set: set[str] = set()
        unrestricted = True
        # only the WHERE part (after the WHERE keyword) restricts src; the SET
        # clause must not be mistaken for a restriction
        wpos = re.search(r"\bWHERE\b", stmt, re.IGNORECASE)
        where_part = stmt[wpos.end():] if wpos else ""
        for m in WHERE_EQ.finditer(where_part):
            unrestricted = False
            src_set.add(m.group(1))
        for m in WHERE_IN.finditer(where_part):
            unrestricted = False
            src_set |= _lits(m.group(1))
        for m in PRE_TUPLE.finditer(pre):
            unrestricted = False
            src_set |= _lits(m.group(1))
        for m in PRE_SINGLE.finditer(pre):
            unrestricted = False
            src_set.add(m.group(1))

        sites.append({
            "file": f"backend/{rel}",
            "line": i,
            "function": fname,
            "dst_set": None if dst_is_client else sorted(dst_set),
            "dst_is_client_input": dst_is_client,
            "src_set": sorted(src_set),
            "unrestricted_src": unrestricted,
            "snippet": ln.strip()[:110],
        })
    return sites


def build_provenance(contract_edges: set[tuple[str, str]],
                     all_states: list[str]) -> dict[str, Any]:
    all_sites: list[dict[str, Any]] = []
    for rel in SCAN_FILES:
        all_sites.extend(extract_sites(rel))

    prov: dict[str, list[dict[str, Any]]] = {}
    covered = 0
    uncovered: list[dict[str, Any]] = []
    for site in all_sites:
        srcs = set(all_states) if site["unrestricted_src"] else set(site["src_set"])
        dsts = set(all_states) if site["dst_is_client_input"] else set(site["dst_set"])
        matched = sorted(
            f"{s}->{d}" for (s, d) in contract_edges
            if s in srcs and d in dsts
        )
        if matched:
            covered += 1
            for edge in matched:
                prov.setdefault(edge, []).append({
                    "file": site["file"], "line": site["line"],
                    "function": site["function"], "snippet": site["snippet"],
                })
        else:
            uncovered.append(site)

    total = len(all_sites)
    coverage = (covered / total) if total else 0.0
    return {
        "criterion": "C4_table_completeness",
        "scan_files": [f"backend/{r}" for r in SCAN_FILES],
        "table_filter": MISSION_TABLE,
        "write_sites_total": total,
        "write_sites_covered": covered,
        "coverage": round(coverage, 4),
        "target": 0.95,
        "pass": coverage >= 0.95,
        "uncovered_sites": uncovered,
        "provenance": prov,
    }


def main() -> None:
    from tools.m34564.lsm.checker import graph
    g = graph()
    contract_edges = {(s, t) for s, dsts in g["edges"].items() for t in dsts}
    result = build_provenance(contract_edges, g["states"])
    out = Path(__file__).resolve().parent / "coverage.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(json.dumps({
        "total": result["write_sites_total"],
        "covered": result["write_sites_covered"],
        "coverage": result["coverage"],
        "pass": result["pass"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
