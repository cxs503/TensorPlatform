"""capability_ledger_auto 命令行入口。

用法（仓根执行）::

    python3 -m tools.capability_ledger_auto.cli register \
        --slug <capability_slug> \
        --report docs/m.../evidence/<slug>/report.json \
        --artifacts docs/m.../evidence/<slug>/artifacts \
        --origin-node <node-id>

    python3 -m tools.capability_ledger_auto.cli promote \
        --slug <capability_slug> --report <report.json> --artifacts <dir> \
        --review-node <node-id> [--review-verdicts <review_report.json>] \
        [--node <operator-node-id>]

    python3 -m tools.capability_ledger_auto.cli verify --slug <slug> [--artifacts <dir>]
    python3 -m tools.capability_ledger_auto.cli rollback --slug <slug> --reason <text> [--node <id>]
    python3 -m tools.capability_ledger_auto.cli status [--slug <slug>]
    python3 -m tools.capability_ledger_auto.cli audit-log [--slug <slug>]

所有输出为 JSON（stdout），退出码 0=成功/状态可读，1=裁决拒绝或错误。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.capability_ledger_auto.evidence import (  # noqa: E402
    EvidenceChain,
    EvidenceError,
    register_artifacts,
)
from tools.capability_ledger_auto.promoter import (  # noqa: E402
    ACTION_PROMOTE,
    ACTION_ROLLBACK,
    AutoPromoter,
    PromotionError,
)

DEFAULT_LEDGER = _REPO_ROOT / "artifacts" / "capability_ledger" / "capability_ledger.json"


def _load_chain(args: argparse.Namespace) -> EvidenceChain:
    """从 report.json + 已登记工件构造证据链（register 时现场登记 sha256）。"""
    report = Path(args.report)
    if not report.is_absolute():
        report = _REPO_ROOT / report
    art = Path(args.artifacts) if args.artifacts else report.parent / "artifacts"
    if not art.is_absolute():
        art = _REPO_ROOT / art
    sha_list = register_artifacts(art)
    return EvidenceChain(
        capability_slug=args.slug,
        verdict_report_path=str(report.relative_to(_REPO_ROOT)) if report.is_relative_to(_REPO_ROOT) else str(report),
        artifact_sha256_list=sha_list,
        review_node_id=args.review_node,
        origin_node_id=args.origin_node,
        meta={"artifacts_dir": str(art.relative_to(_REPO_ROOT)) if art.is_relative_to(_REPO_ROOT) else str(art)},
    )


def _load_review_verdicts(path: Optional[str]) -> Optional[List[Dict[str, Any]]]:
    if not path:
        return None
    p = Path(path)
    if not p.is_absolute():
        p = _REPO_ROOT / p
    doc = json.loads(p.read_text(encoding="utf-8"))
    return doc.get("verdicts")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="capability_ledger_auto")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="台账 JSON 路径")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_reg = sub.add_parser("register", help="登记证据链（sha256 现场登记）")
    p_reg.add_argument("--slug", required=True)
    p_reg.add_argument("--report", required=True)
    p_reg.add_argument("--artifacts", default=None)
    p_reg.add_argument("--origin-node", default=None)
    p_reg.add_argument("--review-node", default=None)

    p_pro = sub.add_parser("promote", help="三件套裁决 → 升账/拒绝")
    p_pro.add_argument("--slug", required=True)
    p_pro.add_argument("--report", required=True)
    p_pro.add_argument("--artifacts", default=None)
    p_pro.add_argument("--origin-node", default=None)
    p_pro.add_argument("--review-node", default=None)
    p_pro.add_argument("--review-verdicts", default=None, help="复核节点独立复跑的 report.json")
    p_pro.add_argument("--node", default=None, help="操作节点 id（审计日志）")

    p_ver = sub.add_parser("verify", help="复跑工件 sha256 门（防篡改巡检）")
    p_ver.add_argument("--slug", required=True)
    p_ver.add_argument("--artifacts", default=None)

    p_rb = sub.add_parser("rollback", help="回滚 PROMOTED → WITHHELD")
    p_rb.add_argument("--slug", required=True)
    p_rb.add_argument("--reason", required=True)
    p_rb.add_argument("--node", default=None)
    p_rb.add_argument("--artifacts", default=None)

    p_st = sub.add_parser("status", help="auto_promotion 状态视图")
    p_st.add_argument("--slug", default=None)

    p_al = sub.add_parser("audit-log", help="审计日志（JSONL 逐行）")
    p_al.add_argument("--slug", default=None)

    args = ap.parse_args(argv)
    promoter = AutoPromoter(args.ledger)

    try:
        if args.cmd == "register":
            chain = _load_chain(args)
            print(json.dumps({"status": "registered", "chain": chain.to_dict()},
                             ensure_ascii=False, indent=1))
            return 0

        if args.cmd == "promote":
            chain = _load_chain(args)
            dec = promoter.promote(
                args.slug, chain,
                artifacts_dir=args.artifacts,
                review_verdicts=_load_review_verdicts(args.review_verdicts),
                node_id=args.node,
            )
            print(json.dumps(dec.to_dict(), ensure_ascii=False, indent=1))
            return 0 if dec.ok else 1

        if args.cmd == "verify":
            promos = promoter.doc.get("auto_promotion") or {}
            rec = promos.get(args.slug)
            if rec is None:
                print(json.dumps({"status": "error", "reason": f"无 auto_promotion 记录：{args.slug}"},
                                 ensure_ascii=False))
                return 1
            chain = EvidenceChain.from_dict(rec["evidence_chain"])
            root = Path(promoter.ledger_path).resolve().parents[2]
            art = Path(args.artifacts) if args.artifacts else \
                Path(chain.meta.get("artifacts_dir", ""))
            if not art.is_absolute():
                art = root / art
            from tools.capability_ledger_auto.evidence import check_artifact_sha256
            g = check_artifact_sha256(art, chain.artifact_sha256_list)
            print(json.dumps({"status": "ok" if g.ok else "tampered", "gate": g.to_dict()},
                             ensure_ascii=False, indent=1))
            return 0 if g.ok else 1

        if args.cmd == "rollback":
            promos = promoter.doc.get("auto_promotion") or {}
            rec = promos.get(args.slug)
            chain = EvidenceChain.from_dict(rec["evidence_chain"]) if rec else None
            dec = promoter.rollback(args.slug, args.reason, node_id=args.node,
                                    artifacts_dir=args.artifacts, chain=chain)
            print(json.dumps(dec.to_dict(), ensure_ascii=False, indent=1))
            return 0 if dec.ok else 1

        if args.cmd == "status":
            print(json.dumps(promoter.status(args.slug), ensure_ascii=False, indent=1))
            return 0

        if args.cmd == "audit-log":
            rows = promoter.audit_history()
            if args.slug:
                rows = [r for r in rows if r.get("capability_slug") == args.slug]
            print(json.dumps(rows, ensure_ascii=False, indent=1))
            return 0

    except (EvidenceError, PromotionError) as e:
        print(json.dumps({"status": "error", "reason": str(e)}, ensure_ascii=False))
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
