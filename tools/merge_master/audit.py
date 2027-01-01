"""append-only 审计链：每条记录带前序哈希，事后可校验未被篡改/未缺行。

为什么不是普通日志：合并口是**治理动作**（会把 PR 并进 main）。owner 纪律要求
「治理预算内动作全落审计」且「带回滚路径」。哈希链是最小成本的防篡改证据：
任何一条被改写或删除，``verify`` 立刻指出第一条断链。
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

GENESIS = "0" * 64


def _unique_object(pairs):
    """Reject duplicate JSON keys, including nested payload objects."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate audit object key")
        result[key] = value
    return result


def _validate_object_keys(payload: Any) -> None:
    """Reject implicit JSON key coercion before the ledger is mutated."""
    pending = [payload]
    seen = set()
    while pending:
        value = pending.pop()
        if not isinstance(value, (dict, list, tuple)) or id(value) in seen:
            continue
        seen.add(id(value))
        if isinstance(value, dict):
            if any(not isinstance(key, str) for key in value):
                raise ValueError("audit object keys must be strings")
            pending.extend(value.values())
        else:
            pending.extend(value)


def _canon(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def _validate_digest_fields(ts: str, kind: str) -> None:
    # The legacy digest is delimiter-separated. The writer emits ISO timestamps,
    # so a pipe in ts can only introduce an ambiguous field boundary.
    if not isinstance(ts, str) or "|" in ts or not isinstance(kind, str):
        raise ValueError("invalid audit timestamp or kind")


def _digest(prev: str, seq: int, ts: str, kind: str, payload: Any) -> str:
    _validate_digest_fields(ts, kind)
    return hashlib.sha256(
        ("%s|%d|%s|%s|%s" % (prev, seq, ts, kind, _canon(payload)))
        .encode("utf-8")).hexdigest()


class AuditLog:
    """JSONL 哈希链审计账本（append-only，fsync 落盘）。"""

    def __init__(self, path: str, *, fsync: bool = True):
        self.path = str(path)
        self.fsync = fsync
        d = os.path.dirname(self.path)
        if d:
            os.makedirs(d, exist_ok=True)
        self._seq = 0
        self._last = GENESIS
        self._load_tail()

    # -- 内部 ---------------------------------------------------------------
    def _load_tail(self) -> None:
        if not os.path.exists(self.path):
            return
        report, seq = _scan_chain(self.path)
        if not report["ok"]:
            bad = report["first_bad"]
            raise ValueError("invalid audit chain at line %d: %s" %
                             (bad["line"], bad["reason"]))
        self._seq, self._last = seq, report["head"]

    # -- 写 -----------------------------------------------------------------
    def append(self, kind: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        _validate_object_keys(payload)
        seq = self._seq + 1
        ts = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        h = _digest(self._last, seq, ts, kind, payload)
        rec = {"seq": seq, "ts": ts, "kind": kind, "payload": payload,
               "prev": self._last, "hash": h}
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(_canon(rec) + "\n")
            fh.flush()
            if self.fsync:
                os.fsync(fh.fileno())
        self._seq, self._last = seq, h
        return rec

    # -- 读 -----------------------------------------------------------------
    def records(self) -> List[Dict[str, Any]]:
        """Return only records verified in one scan against this instance's head."""
        out: List[Dict[str, Any]] = []
        try:
            report, seq = _scan_chain(self.path, records=out)
        except FileNotFoundError:
            if self.head == (0, GENESIS):
                return []
            raise ValueError("audit file missing after initialization") from None
        if not report["ok"]:
            bad = report["first_bad"]
            raise ValueError("invalid audit chain at line %d: %s" %
                             (bad["line"], bad["reason"]))
        if (seq, report["head"]) != self.head:
            raise ValueError("audit head mismatch")
        return out

    @property
    def head(self) -> Tuple[int, str]:
        return self._seq, self._last


def verify(path: str, *, expected_head: Optional[str] = None) -> Dict[str, Any]:
    """Verify internal integrity and optionally an independently retained exact head.

    A valid prefix alone cannot detect tail truncation. A trusted checkpoint
    must be obtained outside the file being verified. This is an exact
    snapshot comparison, not a proof of who executed the actions.
    """
    if expected_head is not None and (
            not isinstance(expected_head, str) or len(expected_head) != 64
            or any(ch not in "0123456789abcdef" for ch in expected_head)):
        raise ValueError("invalid expected audit head")
    if not os.path.exists(path):
        return {"ok": False, "records": 0, "first_bad": None,
                "error": "audit file missing", "head": None}
    report = _scan_chain(path)[0]
    if expected_head is not None and report["ok"] and report["head"] != expected_head:
        return dict(report, ok=False, error="audit head mismatch",
                    expected_head=expected_head)
    return report


def _scan_chain(path: str, *, records: Optional[List[Dict[str, Any]]] = None) -> Tuple[Dict[str, Any], int]:
    """Validate from genesis and return the verified sequence and report."""
    prev, seq_expect = GENESIS, 1
    n, first_bad = 0, None
    with open(path, "rb") as fh:
        for i, raw in enumerate(fh, start=1):
            if not raw.strip():
                continue
            n = i
            # The writer always terminates records. Appending to an
            # unterminated JSON object would join two records on one line.
            if not raw.endswith(b"\n"):
                first_bad = {"line": i, "reason": "unterminated_record"}
                break
            try:
                rec = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
                if (not isinstance(rec, dict)
                        or type(rec.get("seq")) is not int
                        or not isinstance(rec.get("ts"), str)
                        or not isinstance(rec.get("kind"), str)
                        or set(rec) != {"seq", "ts", "kind", "payload", "prev", "hash"}):
                    raise ValueError("invalid record")
                want = _digest(prev, rec["seq"], rec["ts"], rec["kind"],
                               rec["payload"])
            except (ValueError, TypeError, RecursionError):
                first_bad = {"line": i, "reason": "invalid_record"}
                break
            if (rec.get("prev") != prev or rec.get("hash") != want
                    or rec["seq"] != seq_expect):
                first_bad = {"line": i, "reason": "chain_break"}
                break
            prev, seq_expect = rec["hash"], seq_expect + 1
            if records is not None:
                records.append(rec)
    return ({"ok": first_bad is None, "records": n, "first_bad": first_bad,
             "head": prev if first_bad is None else None}, seq_expect - 1)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sleep_until(deadline: float) -> None:
    time.sleep(max(0.0, deadline - time.time()))


def _unused(_x: Optional[int] = None) -> None:  # pragma: no cover
    return None
