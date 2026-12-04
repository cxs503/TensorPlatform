#!/usr/bin/env python3
"""G-SAMPLE schema + backfill pipeline tests (m30164).

Domain-neutral by construction: every fixture uses synthetic domain labels
(``syn_domain_a`` / ``syn_domain_b``) and synthetic input/output keys, per the
platform iron rule (test fixtures use synthetic domain names; no discipline
or geometry class is named anywhere in this file).

Covers:
  (a) schema validity and record validation (positive + negative controls)
  (b) profile merging (data-injected constraints, base never mutated)
  (c) backfill pipeline: ingest / validate / dedupe / report numbers
  (d) store: idempotent load + audit read-back
  (e) CLI smoke
"""
import copy
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine  # noqa: E402

from services.g_sample import (  # noqa: E402
    DEFAULT_SCHEMA_PATH,
    SCHEMA_VERSION,
    backfill,
    load_schema,
    merge_profile,
    record_digest,
    validate_record,
)
from services.g_sample.store import audit, load_records  # noqa: E402

# ---------------------------------------------------------------------------
# synthetic fixtures (synthetic domain names only)
# ---------------------------------------------------------------------------


def make_record(seq: int = 1, domain: str = "syn_domain_a",
                status: str = "PASS", level: str = "REAL",
                extra_inputs=None) -> dict:
    rec = {
        "schema_version": SCHEMA_VERSION,
        "sample_id": f"GS-syn{seq:04d}",
        "domain": domain,
        "case_id": f"case-{seq:03d}",
        "source_ref": f"artifacts/synthetic/corpus_{seq}.json",
        "inputs": {"x1": 1.0 * seq, "x2": 2.0},
        "outputs": {"y1": 3.0 * seq, "y2": -1.5},
        "reference": {"source": "synthetic-analytic",
                      "values": {"y1": 3.0 * seq}},
        "error_pct": {"y1": 0.0},
        "validation_status": status,
        "evidence_level": level,
        "provenance": {
            "extracted_from": f"artifacts/synthetic/corpus_{seq}.json",
            "extracted_at": "2026-12-04T00:00:00+00:00",
            "extractor": "g_sample.backfill/1.0",
            "schema_version": SCHEMA_VERSION,
        },
        "tags": ["synthetic", "fixture"],
    }
    if extra_inputs:
        rec["inputs"].update(extra_inputs)
    return rec


@pytest.fixture()
def schema() -> dict:
    return load_schema()


# ---------------------------------------------------------------------------
# (a) schema validity + record validation
# ---------------------------------------------------------------------------


def test_schema_is_valid_draft_2020_12(schema):
    import jsonschema
    jsonschema.Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["additionalProperties"] is False


def test_schema_path_resolves():
    assert DEFAULT_SCHEMA_PATH.is_file()


def test_valid_record_passes(schema):
    assert validate_record(make_record(), schema) == []


def test_missing_required_field_rejected(schema):
    rec = make_record()
    del rec["provenance"]
    errors = validate_record(rec, schema)
    assert errors and any("provenance" in e for e in errors)


def test_bad_enum_rejected(schema):
    rec = make_record(status="MAYBE")
    errors = validate_record(rec, schema)
    assert errors and any("validation_status" in e for e in errors)


def test_bad_evidence_level_rejected(schema):
    rec = make_record(level="GOLD")
    errors = validate_record(rec, schema)
    assert errors and any("evidence_level" in e for e in errors)


def test_bad_sample_id_pattern_rejected(schema):
    rec = make_record()
    rec["sample_id"] = "SPL-12345-resistance-001"  # wrong prefix convention
    errors = validate_record(rec, schema)
    assert errors and any("sample_id" in e for e in errors)


def test_unknown_top_level_field_rejected(schema):
    rec = make_record()
    rec["ship_type"] = "barge"  # domain vocabulary must not leak in
    errors = validate_record(rec, schema)
    assert errors and any("ship_type" in e for e in errors)


def test_reference_requires_source(schema):
    rec = make_record()
    rec["reference"] = {"values": {"y1": 1.0}}
    errors = validate_record(rec, schema)
    assert errors and any("reference" in e for e in errors)


def test_non_object_record_rejected(schema):
    errors = validate_record([1, 2, 3], schema)
    assert errors


# ---------------------------------------------------------------------------
# (b) profile merging
# ---------------------------------------------------------------------------

SYN_PROFILE = {
    "properties": {
        "inputs": {
            "required": ["x1", "x3"],
            "properties": {
                "x3": {"type": "number", "minimum": 0.0, "maximum": 10.0}
            }
        }
    },
    "allOf": [
        {"properties": {"domain": {"enum": ["syn_domain_a", "syn_domain_b"]}}}
    ],
}


def test_profile_adds_input_requirement(schema):
    merged = merge_profile(schema, SYN_PROFILE)
    good = make_record(extra_inputs={"x3": 0.5})
    assert validate_record(good, merged) == []
    bad = make_record()  # missing x3
    errors = validate_record(bad, merged)
    assert errors and any("x3" in e for e in errors)


def test_profile_range_enforced(schema):
    merged = merge_profile(schema, SYN_PROFILE)
    bad = make_record(extra_inputs={"x3": 42.0})
    errors = validate_record(bad, merged)
    assert errors and any("x3" in e for e in errors)


def test_profile_all_of_enforced(schema):
    merged = merge_profile(schema, SYN_PROFILE)
    bad = make_record(domain="syn_domain_c")
    errors = validate_record(bad, merged)
    assert errors


def test_profile_does_not_mutate_base(schema):
    frozen = copy.deepcopy(schema)
    merge_profile(schema, SYN_PROFILE)
    assert schema == frozen


def test_merged_schema_still_valid(schema):
    import jsonschema
    merged = merge_profile(schema, SYN_PROFILE)
    jsonschema.Draft202012Validator.check_schema(merged)


def test_merge_empty_profile_is_identity(schema):
    assert merge_profile(schema, None) == schema
    assert merge_profile(schema, {}) == schema


# ---------------------------------------------------------------------------
# (c) backfill pipeline
# ---------------------------------------------------------------------------


def _write_jsonl(path, records):
    with open(path, "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def test_backfill_mixed_corpus(tmp_path, schema):
    good1 = make_record(1)
    good2 = make_record(2, domain="syn_domain_b", status="HONEST_FAIL",
                        level="MOCK")
    bad = make_record(3)
    bad["validation_status"] = "NOPE"
    dup = json.loads(json.dumps(good1))  # exact duplicate of good1
    _write_jsonl(tmp_path / "corpus.jsonl", [good1, good2, bad, dup])

    report = backfill([tmp_path / "corpus.jsonl"], schema,
                      out_dir=tmp_path / "out", run_id="test-run")

    assert report["totals"]["read"] == 4
    assert report["totals"]["accepted"] == 2
    assert report["totals"]["rejected"] == 2
    assert report["totals"]["invalid_schema"] == 1
    assert report["totals"]["duplicates"] == 1
    assert report["by_domain"] == {"syn_domain_a": 1, "syn_domain_b": 1}
    assert report["by_validation_status"] == {"HONEST_FAIL": 1, "PASS": 1}
    assert report["by_evidence_level"] == {"MOCK": 1, "REAL": 1}
    assert report["run_id"] == "test-run"
    assert report["profile_applied"] is False
    assert len(report["inputs"]) == 1
    assert report["inputs"][0]["records"] == 4
    assert len(report["inputs"][0]["sha256"]) == 64

    accepted = (tmp_path / "out" / "accepted.jsonl").read_text().strip().splitlines()
    assert len(accepted) == 2
    rejected = (tmp_path / "out" / "rejected.jsonl").read_text().strip().splitlines()
    assert len(rejected) == 2
    on_disk = json.loads((tmp_path / "out" / "report.json").read_text())
    assert on_disk["totals"] == report["totals"]


def test_backfill_json_array_input(tmp_path, schema):
    recs = [make_record(1), make_record(2)]
    (tmp_path / "corpus.json").write_text(json.dumps(recs), encoding="utf-8")
    report = backfill([tmp_path / "corpus.json"], schema)
    assert report["totals"]["accepted"] == 2
    assert report["totals"]["read"] == 2


def test_backfill_with_profile(tmp_path, schema):
    good = make_record(1, extra_inputs={"x3": 0.25})
    bad = make_record(2)  # missing profile-required x3
    _write_jsonl(tmp_path / "corpus.jsonl", [good, bad])
    report = backfill([tmp_path / "corpus.jsonl"], schema,
                      profile=SYN_PROFILE, out_dir=tmp_path / "out")
    assert report["profile_applied"] is True
    assert report["totals"]["accepted"] == 1
    assert report["totals"]["invalid_schema"] == 1
    assert any("x3" in e for r in report["rejected"] for e in r["errors"])


def test_backfill_non_object_line_rejected(tmp_path, schema):
    p = tmp_path / "corpus.jsonl"
    p.write_text(json.dumps(make_record(1)) + "\n" + "42\n", encoding="utf-8")
    report = backfill([p], schema)
    assert report["totals"]["accepted"] == 1
    assert report["totals"]["invalid_schema"] == 1
    assert report["rejected"][0]["errors"] == ["record is not a JSON object"]


def test_digest_is_canonical_and_stable():
    a = make_record(1)
    b = json.loads(json.dumps(a))
    # reorder keys: canonical form must give the same digest
    b = {k: b[k] for k in sorted(b, reverse=True)}
    assert record_digest(a) == record_digest(b)
    c = make_record(2)
    assert record_digest(a) != record_digest(c)


# ---------------------------------------------------------------------------
# (d) store: idempotent load + audit
# ---------------------------------------------------------------------------


def test_store_load_idempotent_and_audit(tmp_path, schema):
    engine = create_engine(f"sqlite:///{tmp_path / 'gsample.db'}")
    recs = [make_record(1), make_record(2, domain="syn_domain_b",
                         status="FAIL", level="STUB")]
    first = load_records(engine, recs)
    assert first == {"inserted": 2, "skipped_existing": 0, "total_after": 2}
    second = load_records(engine, recs)
    assert second == {"inserted": 0, "skipped_existing": 2, "total_after": 2}

    rep = audit(engine)
    assert rep["total"] == 2
    assert rep["unique_digests"] == 2
    assert rep["duplicate_free_rate"] == 1.0
    assert rep["by_domain"] == {"syn_domain_a": 1, "syn_domain_b": 1}
    assert rep["by_validation_status"] == {"FAIL": 1, "PASS": 1}
    assert rep["by_evidence_level"] == {"REAL": 1, "STUB": 1}


def test_store_partial_rerun(tmp_path, schema):
    engine = create_engine(f"sqlite:///{tmp_path / 'gsample.db'}")
    load_records(engine, [make_record(1)])
    rec2 = make_record(2)
    rec3 = make_record(3)
    res = load_records(engine, [rec2, rec3, make_record(1)])
    assert res["inserted"] == 2
    assert res["skipped_existing"] == 1
    assert res["total_after"] == 3


# ---------------------------------------------------------------------------
# (e) CLI smoke
# ---------------------------------------------------------------------------


def test_cli_backfill_smoke(tmp_path, schema, capsys):
    from services.g_sample.cli import main

    _write_jsonl(tmp_path / "corpus.jsonl", [make_record(1), make_record(2)])
    rc = main(["backfill", "--input", str(tmp_path / "corpus.jsonl"),
               "--out", str(tmp_path / "out"), "--run-id", "cli-smoke"])
    assert rc == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["totals"]["accepted"] == 2
    assert (tmp_path / "out" / "report.json").is_file()
