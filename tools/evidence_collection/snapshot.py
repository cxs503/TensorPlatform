"""Complete, byte-preserving archives for offline evidence replay.

An archive proves integrity and consistency, not that its producer is trusted or
that a historical service is still deployed. The manifest and its source commit
must be reviewed together. Missing evidence is never replaced by test fixtures.
"""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
from pathlib import Path, PurePosixPath

from . import artifacts, runtime
from .grade import RULESET, grade, tally
from .spec import spec_sha256

ARCHIVE_SCHEMA = "evidence_collection.archive.v1"
DEFAULT_ARCHIVE = "data/evidence_collection/snapshot"


class SnapshotError(ValueError):
    """A snapshot cannot be safely archived or restored."""


def _json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise SnapshotError(f"JSON object required: {path.name}")
    return value


def _safe_file(root: Path, relative: str) -> Path:
    rel = PurePosixPath(relative)
    if (not relative or rel.is_absolute() or ".." in rel.parts or "\\" in relative
            or str(rel) != relative):
        raise SnapshotError(f"unsafe relative path: {relative!r}")
    path = root
    if root.is_symlink():
        raise SnapshotError("symlink archive root")
    for part in rel.parts:
        path = path / part
        if path.is_symlink():
            raise SnapshotError(f"symlink in snapshot: {relative}")
    if not path.is_file():
        raise SnapshotError(f"missing file: {relative}")
    return path


def required_files(spec: dict) -> list[str]:
    """The inventory comes from the spec, never from a possibly truncated summary."""
    slugs = [artifacts.slug(cap) for cap in spec["capabilities"]]
    if len(slugs) != len(set(slugs)):
        raise SnapshotError("capability path collision")
    names = ["summary.json", "ledger_view.json"]
    for slug in slugs:
        if slug in {".", "..", ""} or "\\" in slug:
            raise SnapshotError("unsafe capability path")
        names.extend([f"{slug}/acceptance.json", f"{slug}/criteria_table.md"])
    return sorted(names)


def verify_snapshot(spec: dict, summary_path: Path, *, root: Path) -> dict:
    """Fail closed on missing, incomplete, inconsistent or differently specified data."""
    failures: list[dict] = []
    verified = 0
    expected = set(spec["capabilities"])
    spec_digest = spec_sha256(spec)
    out = summary_path.parent

    def check(ok: bool, code: str, cap: str | None = None) -> None:
        if not ok:
            failures.append({"code": code, **({"capability": cap} if cap else {})})

    def result() -> dict:
        return {"schema": "evidence_collection.verify.v2", "verified": verified,
                "total": len(expected), "spec_sha256": spec_digest,
                "evidence_scope": "historical_snapshot_replay", "failures": failures,
                "pass": not failures}

    try:
        required_files(spec)
        summary = _json(_safe_file(out, summary_path.name))
        view = _json(_safe_file(out, "ledger_view.json"))
        caps = summary["capabilities"]
        records = view["records"]
        if not isinstance(caps, dict) or not isinstance(records, dict):
            raise SnapshotError("capabilities and records must be objects")
        check(set(caps) == expected, "SUMMARY_CAPABILITIES_MISMATCH")
        check(set(records) == expected, "LEDGER_CAPABILITIES_MISMATCH")
        check(summary.get("schema") == "evidence_collection.summary.v1", "SUMMARY_SCHEMA_MISMATCH")
        check(view.get("schema") == "evidence_collection.ledger_view.v1", "LEDGER_SCHEMA_MISMATCH")
        check(summary.get("spec_sha256") == spec_digest, "SPEC_SHA256_MISMATCH")
        check(summary.get("thresholds") == spec["thresholds"], "THRESHOLDS_MISMATCH")
        check(summary.get("ruleset") == RULESET, "RULESET_MISMATCH")
        check(summary.get("ledger", {}).get("path") == spec["sources"]["ledger"],
              "SOURCE_LEDGER_PATH_MISMATCH")
        check(view.get("coverage") == summary.get("coverage"), "LEDGER_COVERAGE_MISMATCH")
        check(view.get("level_distribution") == summary.get("level_distribution"),
              "LEDGER_DISTRIBUTION_MISMATCH")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        failures.append({"code": "SNAPSHOT_UNAVAILABLE", "detail": str(exc)})
        return result()

    levels, covered, signals_by_cap = {}, [], {}
    for cap in sorted(expected):
        before = len(failures)
        try:
            slug = artifacts.slug(cap)
            payload = _json(_safe_file(out, f"{slug}/acceptance.json"))
            table = _safe_file(out, f"{slug}/criteria_table.md").read_text(encoding="utf-8")
            rec = records[cap]
            signals = payload["signals"]
            declaration = spec["capabilities"][cap]
            ref_spec = declaration.get("reference")
            ref_signal = signals.get("reference")
            check(bool(ref_spec) == bool(ref_signal), "REFERENCE_PRESENCE_MISMATCH", cap)
            if ref_spec and ref_signal:
                expected_ref = {"path": ref_spec["path"], "value_path": ref_spec["value_path"],
                    "aggregate": ref_spec.get("aggregate", "worst"),
                    "tolerance_pct": float(ref_spec.get("tolerance_pct", 3.0)),
                    "metric": ref_spec.get("metric", "")}
                check(all(ref_signal.get(k) == v for k, v in expected_ref.items()),
                      "REFERENCE_SPEC_MISMATCH", cap)
            tests_spec = declaration.get("tests") or []
            tests_signal = signals.get("tests")
            check(bool(tests_spec) == bool(tests_signal), "TESTS_PRESENCE_MISMATCH", cap)
            if tests_spec and tests_signal:
                check(tests_signal.get("modules") == tests_spec, "TEST_MODULES_MISMATCH", cap)
            surface_spec = declaration.get("surface") or []
            surface = signals.get("surface")
            check(bool(surface_spec) == bool(surface), "SURFACE_PRESENCE_MISMATCH", cap)
            if surface_spec and surface:
                check(surface.get("declared") == len(surface_spec), "SURFACE_COUNT_MISMATCH", cap)
                present = surface.get("present") or []
                absent = surface.get("absent") or []
                if surface.get("status") == "NOT_EXECUTED":
                    check(not present and not absent, "UNEXECUTED_SURFACE_RESULTS", cap)
                else:
                    patterns = [item["pattern"] for item in present + absent]
                    check(sorted(patterns) == sorted(surface_spec), "SURFACE_INVENTORY_MISMATCH", cap)
                    check(all(item.get("matches") and all(p.startswith(item["pattern"])
                        for p in item["matches"]) for item in present) and
                        all(not item.get("matches") for item in absent), "SURFACE_MATCHES_MISMATCH", cap)
                    check(surface.get("status") == ("FAIL" if absent else "PASS"),
                          "SURFACE_STATUS_MISMATCH", cap)
            replay = grade(signals, spec["thresholds"])
            signals_by_cap[cap] = signals
            levels[cap] = replay["level"]
            if replay["executed_evidence_items"] > 0:
                covered.append(cap)
            check(payload.get("schema") == "evidence_collection.acceptance.v1", "ACCEPTANCE_SCHEMA_MISMATCH", cap)
            check(payload.get("capability") == cap, "CAPABILITY_ID_MISMATCH", cap)
            check(payload.get("acceptance_sha256") == artifacts.payload_sha256(payload), "ACCEPTANCE_SHA256_MISMATCH", cap)
            check(payload.get("inputs", {}).get("spec_sha256") == spec_digest, "ACCEPTANCE_SPEC_MISMATCH", cap)
            expected_inputs = {"spec_sha256": spec_digest,
                "ledger_path": summary["ledger"]["path"],
                "ledger_sha256": summary["ledger"].get("sha256_before"),
                "openapi_sha256": summary["runtime"].get("openapi_sha256"),
                "runtime_base_url": summary["runtime"].get("base_url"), "ruleset": RULESET}
            check(payload.get("inputs") == expected_inputs, "ACCEPTANCE_INPUTS_MISMATCH", cap)
            check(payload.get("ruleset") == RULESET, "ACCEPTANCE_RULESET_MISMATCH", cap)
            for key in ("level", "reason_codes", "counts", "executed_evidence_items"):
                check(payload.get(key) == replay[key], f"ACCEPTANCE_{key.upper()}_MISMATCH", cap)
                check(caps.get(cap, {}).get(key) == replay[key], f"SUMMARY_{key.upper()}_MISMATCH", cap)
            for key in ("level", "reason_codes", "executed_evidence_items"):
                check(rec.get(key) == replay[key], f"LEDGER_{key.upper()}_MISMATCH", cap)
            check(rec.get("acceptance_sha256") == payload.get("acceptance_sha256"), "LEDGER_DIGEST_MISMATCH", cap)
            check((view.get("levels") or {}).get(cap) == replay["level"], "LEDGER_LEVELS_MISMATCH", cap)
            digest = hashlib.sha256(json.dumps(replay["signals_digest_inputs"],
                sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
            check(caps.get(cap, {}).get("signals_digest") == digest, "SIGNALS_DIGEST_MISMATCH", cap)
            expected_table = artifacts.table_document(cap, replay, signals, payload["inputs"])
            check(table == expected_table, "CRITERIA_TABLE_MISMATCH", cap)
            body = artifacts.criteria_table(signals)
            rows = sum(1 for line in body.splitlines() if line.startswith("| ")
                       and not line.startswith("| 来源") and not line.startswith("| ---"))
            check(rec.get("criteria_rows") == rows, "CRITERIA_ROWS_MISMATCH", cap)
            check(payload.get("criteria_table_md") == f"criteria_table.md ({len(body)} chars)",
                  "CRITERIA_TABLE_DESCRIPTOR_MISMATCH", cap)
            # Recorded links must address this bundle's canonical runtime destination.
            target = PurePosixPath(spec["sources"]["out_dir"])
            check(rec.get("acceptance_path") == str(target / slug / "acceptance.json"), "ACCEPTANCE_PATH_MISMATCH", cap)
            check(rec.get("criteria_table_path") == str(target / slug / "criteria_table.md"), "CRITERIA_PATH_MISMATCH", cap)
            declared = {p["id"]: p for p in spec["capabilities"][cap].get("probes", [])}
            probes = signals.get("probes") or []
            if summary.get("runtime", {}).get("available"):
                check([p["id"] for p in probes] == list(declared), "PROBE_INVENTORY_MISMATCH", cap)
            else:
                check(not probes, "OFFLINE_PROBES_PRESENT", cap)
            for probe in probes:
                declaration = declared[probe["id"]]
                sweep = declaration.get("sweep")
                check(probe.get("path") == declaration["path"] and
                      probe.get("method") == declaration.get("method", "GET") and
                      probe.get("sweep") == sweep, "PROBE_SPEC_MISMATCH", cap)
                check(len(probe["samples"]) == (len(sweep.get("values", [])) if sweep else 1),
                      "PROBE_SAMPLE_COUNT_MISMATCH", cap)
                for sample in probe["samples"]:
                    if sample.get("status") is not None:
                        check(sample.get("response_sha256") == runtime._sha(sample.get("response")), "RESPONSE_SHA256_MISMATCH", cap)
                rows_replayed = runtime.evaluate_criteria(declaration.get("criteria", []),
                    probe["samples"], (sweep or {}).get("values"))
                check(probe.get("criteria") == rows_replayed, "PROBE_CRITERIA_MISMATCH", cap)
                check(probe.get("executed") == any(s.get("status") is not None for s in probe["samples"]), "PROBE_EXECUTED_MISMATCH", cap)
                probe_digest = runtime._sha({"path": declaration["path"],
                    "samples": [s.get("response_sha256") for s in probe["samples"]],
                    "criteria": [(r["id"], r["verdict"], r["measured"]) for r in rows_replayed]})
                check(probe.get("digest") == probe_digest, "PROBE_DIGEST_MISMATCH", cap)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            failures.append({"code": "CAPABILITY_UNAVAILABLE", "capability": cap, "detail": str(exc)})
        if len(failures) == before:
            verified += 1

    coverage = {"total": len(expected), "covered": len(covered),
                "covered_ids": sorted(covered), "uncovered_ids": sorted(expected - set(covered)),
                "runtime_probe_covered": sum(any((s.get("status") or 0) in range(200, 300)
                    for p in v.get("probes") or [] for s in p["samples"]) for v in signals_by_cap.values()),
                "reference_covered": sum(bool((v.get("reference") or {}).get("sha256")) for v in signals_by_cap.values()),
                "tests_covered": sum((v.get("tests") or {}).get("status") not in (None, "MISSING", "SKIPPED") for v in signals_by_cap.values())}
    check(summary.get("coverage") == coverage, "SUMMARY_COVERAGE_MISMATCH")
    check(summary.get("level_distribution") == tally(list(levels.values())), "SUMMARY_DISTRIBUTION_MISMATCH")
    check(view.get("levels") == levels, "LEDGER_LEVEL_SET_MISMATCH")
    return result()


def _manifest(archive: Path, spec: dict) -> tuple[dict, dict[str, bytes], bytes]:
    manifest_bytes = _safe_file(archive, "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    if not isinstance(manifest, dict):
        raise SnapshotError("manifest must be a JSON object")
    if (manifest.get("schema") != ARCHIVE_SCHEMA or
            not re.fullmatch(r"[0-9a-f]{40}", manifest.get("source_commit", "")) or
            manifest.get("spec_sha256") != spec_sha256(spec) or
            manifest.get("ruleset") != RULESET or
            manifest.get("snapshot_path") != spec["sources"]["out_dir"]):
        raise SnapshotError("archive schema, provenance or spec mismatch")
    entries = manifest.get("files")
    if not isinstance(entries, dict) or set(entries) != set(required_files(spec)):
        raise SnapshotError("archive inventory differs from complete spec inventory")
    contents = {}
    for relative, entry in entries.items():
        digest = entry["sha256"]
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise SnapshotError("invalid object digest")
        obj = f"objects/{digest}.txt"
        if entry["object"] != obj:
            raise SnapshotError("object path must be content addressed")
        path = _safe_file(archive, obj)
        raw = path.read_bytes()
        if len(raw) != entry["size"] or hashlib.sha256(raw).hexdigest() != digest:
            raise SnapshotError(f"archive object digest or size mismatch: {relative}")
        contents[relative] = raw
    actual = {str(p.relative_to(archive).as_posix()) for p in archive.rglob("*") if p.is_file() or p.is_symlink()}
    if actual != {"manifest.json", *(entry["object"] for entry in entries.values())}:
        raise SnapshotError("unlisted files in evidence archive")
    summary = json.loads(contents["summary.json"])
    if not manifest.get("collected_at") or manifest["collected_at"] != summary.get("generated_at"):
        raise SnapshotError("collection timestamp mismatch")
    return manifest, contents, manifest_bytes


def _copy_files(contents: dict[str, bytes], target: Path) -> None:
    for relative, raw in contents.items():
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)


def _validated_contents(archive_dir: str | Path, spec: dict, *, root: Path) -> tuple[dict, dict, bytes]:
    try:
        archive = Path(archive_dir)
        manifest, contents, manifest_bytes = _manifest(archive, spec)
        with tempfile.TemporaryDirectory(prefix="evidence-verify-") as tmp:
            _copy_files(contents, Path(tmp))
            report = verify_snapshot(spec, Path(tmp) / "summary.json", root=root)
        report["source_commit"] = manifest["source_commit"]
        report["archive_files"] = sorted({"manifest.json", *(e["object"] for e in manifest["files"].values())})
        return report, contents, manifest_bytes
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        report = {"schema": "evidence_collection.verify.v2", "pass": False,
                "verified": 0, "total": len(spec["capabilities"]),
                "failures": [{"code": "ARCHIVE_UNAVAILABLE", "detail": str(exc)}]}
        return report, {}, b""


def validate_archive(archive_dir: str | Path, spec: dict, *, root: Path) -> dict:
    """Public preflight for CI and submission filtering; performs no repository writes."""
    return _validated_contents(archive_dir, spec, root=root)[0]


def archive_snapshot(summary_path: Path, spec: dict, target: Path, *, root: Path,
                     source_commit: str) -> dict:
    """Archive only existing verified bytes; never collect or infer missing evidence."""
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise SnapshotError("source_commit must be an explicit full commit SHA")
    if target.exists():
        raise SnapshotError("archive destination exists; choose a new directory")
    # Freeze the input buffers first; validate and archive those exact bytes.
    contents = {name: _safe_file(summary_path.parent, name).read_bytes()
                for name in required_files(spec)}
    with tempfile.TemporaryDirectory(prefix="evidence-freeze-") as tmp:
        _copy_files(contents, Path(tmp))
        report = verify_snapshot(spec, Path(tmp) / "summary.json", root=root)
    if not report["pass"]:
        raise SnapshotError(json.dumps(report["failures"], ensure_ascii=False))
    summary = json.loads(contents["summary.json"])
    manifest = {"schema": ARCHIVE_SCHEMA, "source_commit": source_commit,
                "collected_at": summary["generated_at"], "spec_sha256": spec_sha256(spec),
                "ruleset": RULESET, "snapshot_path": spec["sources"]["out_dir"], "files": {}}
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".evidence-archive-", dir=target.parent) as tmp:
        staged = Path(tmp) / "snapshot"
        staged.mkdir()
        for relative, raw in contents.items():
            digest = hashlib.sha256(raw).hexdigest()
            obj = f"objects/{digest}.txt"
            destination = staged / obj
            destination.parent.mkdir(exist_ok=True)
            destination.write_bytes(raw)
            manifest["files"][relative] = {"sha256": digest, "size": len(raw), "object": obj}
        (staged / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        staged.rename(target)
    return manifest


def restore_archive(archive_dir: Path, spec: dict, *, root: Path) -> dict:
    """Restore only a complete valid archive; preserve failed existing inputs for inspection."""
    report, contents, manifest_bytes = _validated_contents(archive_dir, spec, root=root)
    if not report["pass"]:
        return report
    target_rel = PurePosixPath(spec["sources"]["out_dir"])
    if target_rel.is_absolute() or ".." in target_rel.parts or not target_rel.parts:
        raise SnapshotError("snapshot output must be a repository-relative directory")
    target = root / target_rel
    if target.is_symlink() or any(p.is_symlink() for p in target.parents):
        raise SnapshotError("symlink snapshot output")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".evidence-restore-", dir=target.parent) as tmp:
        staged = Path(tmp) / "snapshot"
        staged.mkdir()
        _copy_files(contents, staged)
        (staged / "archive_manifest.json").write_bytes(manifest_bytes)
        backup = Path(tmp) / "previous"
        if target.exists():
            target.rename(backup)
        try:
            staged.rename(target)
        except OSError:
            if backup.exists():
                backup.rename(target)
            raise
    return report
