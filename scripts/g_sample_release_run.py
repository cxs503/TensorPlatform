#!/usr/bin/env python3
"""G-SAMPLE R1 release run (m30164): synthetic corpus -> backfill -> store -> audit.

Deterministic (seeded) end-to-end demonstration of the G-SAMPLE mechanism on
synthetic data only — per the platform iron rule, no domain vocabulary is
generated or interpreted here.  Every number in ``run_summary.json`` is
computed from the pipeline outputs; nothing is hand-entered.

Usage:
    python3 scripts/g_sample_release_run.py --out docs/m30164/gsample_run \
        [--db-url postgresql://... | --sqlite PATH]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from services.g_sample import SCHEMA_VERSION, backfill, load_schema  # noqa: E402
from services.g_sample.store import audit, load_records  # noqa: E402

SYN_DOMAINS = ("syn_domain_a", "syn_domain_b")
STATUSES = ("PASS", "FAIL", "HONEST_FAIL", "NOT_VALIDATED")
LEVELS = ("REAL", "MOCK", "WITHHELD")


def make_synthetic_record(rng: random.Random, seq: int) -> dict:
    domain = rng.choice(SYN_DOMAINS)
    x1 = round(rng.uniform(0.1, 5.0), 6)
    x2 = round(rng.uniform(0.0, 1.0), 6)
    # synthetic "solver": y1 = x1 * (1 + x2), y2 = x1 - x2
    y1 = round(x1 * (1.0 + x2), 6)
    y2 = round(x1 - x2, 6)
    # synthetic reference with a small deterministic perturbation
    ref_y1 = round(y1 * (1.0 + rng.uniform(-0.02, 0.02)), 6)
    err = round(abs(y1 - ref_y1) / ref_y1 * 100.0, 4) if ref_y1 else 0.0
    status = "PASS" if err <= 3.0 else ("FAIL" if err <= 15.0 else "HONEST_FAIL")
    if rng.random() < 0.1:
        status = "NOT_VALIDATED"
    return {
        "schema_version": SCHEMA_VERSION,
        "sample_id": f"GS-syn{seq:05d}",
        "domain": domain,
        "case_id": f"syn-case-{seq:04d}",
        "source_ref": f"artifacts/synthetic/corpus_{seq:04d}.json",
        "inputs": {"x1": x1, "x2": x2},
        "outputs": {"y1": y1, "y2": y2},
        "reference": {"source": "synthetic-analytic", "values": {"y1": ref_y1}},
        "error_pct": {"y1": err},
        "validation_status": status,
        "evidence_level": rng.choice(LEVELS),
        "provenance": {
            "extracted_from": f"artifacts/synthetic/corpus_{seq:04d}.json",
            "extracted_at": "2026-12-04T00:00:00+00:00",
            "extractor": "g_sample_release_run/1.0",
            "schema_version": SCHEMA_VERSION,
        },
        "tags": ["synthetic", "release-demo"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--db-url", default=None)
    ap.add_argument("--sqlite", default=None)
    ap.add_argument("--n", type=int, default=240)
    ap.add_argument("--seed", type=int, default=30164)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)

    # 1) deterministic synthetic corpus + 3 invalid + 2 duplicates
    records = [make_synthetic_record(rng, i + 1) for i in range(args.n)]
    bad1 = make_synthetic_record(rng, 9001)
    bad1["validation_status"] = "NOPE"                      # bad enum
    bad2 = make_synthetic_record(rng, 9002)
    del bad2["provenance"]                                  # missing required
    bad3 = make_synthetic_record(rng, 9003)
    bad3["sample_id"] = "SPL-9003-syn-001"                   # bad id pattern
    dup1 = json.loads(json.dumps(records[10]))
    dup2 = json.loads(json.dumps(records[100]))
    corpus = records + [bad1, bad2, bad3, dup1, dup2]

    corpus_path = out / "corpus_synthetic.jsonl"
    with open(corpus_path, "w", encoding="utf-8") as fh:
        for rec in corpus:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # 2) backfill (schema validation + dedupe + report)
    schema = load_schema()
    report = backfill([corpus_path], schema, out_dir=out,
                      run_id=f"m30164-r1-seed{args.seed}")

    # 3) store: load accepted into the sample store, then audit read-back
    if args.db_url or args.sqlite:
        from sqlalchemy import create_engine
        engine = create_engine(args.db_url or f"sqlite:///{args.sqlite}")
        accepted = [json.loads(line) for line in
                    (out / "accepted.jsonl").read_text().splitlines()]
        load_result = load_records(engine, accepted)
        audit_result = audit(engine)
    else:
        load_result = audit_result = None

    summary = {
        "mission_id": 30164,
        "run_id": report["run_id"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "corpus_file": str(corpus_path),
        "corpus_records": len(corpus),
        "backfill": {
            "totals": report["totals"],
            "by_domain": report["by_domain"],
            "by_validation_status": report["by_validation_status"],
            "by_evidence_level": report["by_evidence_level"],
            "inputs": report["inputs"],
        },
        "store": {"load": load_result, "audit": audit_result},
    }
    with open(out / "run_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
