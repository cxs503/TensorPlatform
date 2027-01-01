"""Read-only daemon heartbeat health; never grants merge authorization."""
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace

from .runtime_identity import startup_identity, boundary_policy_identity


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate heartbeat key")
        result[key] = value
    return result


def heartbeat_health(path, *, expected_mode, max_age, now=None, expected_repos=None,
                     expected_manifest_sha256=None, expected_package_sha256=None,
                     expected_boundary_policy_sha256=None):
    """Check a completed cycle, not mere process existence or audit integrity."""
    def fail(reason):
        return {"ok": False, "reason": reason}

    if (expected_mode not in ("plan", "execute") or type(max_age) not in (int, float)
            or not math.isfinite(max_age) or max_age <= 0):
        return fail("invalid_health_policy")
    try:
        row = json.loads(Path(path).read_text(encoding="utf-8"),
                         object_pairs_hook=_unique_object)
    except (OSError, ValueError, RecursionError):
        return fail("heartbeat_unavailable_or_invalid")
    if not isinstance(row, dict):
        return fail("invalid_heartbeat")
    if "error" in row:
        return fail("daemon_cycle_error")
    if (type(row.get("pid")) is not int or row["pid"] <= 0
            or type(row.get("cycle")) is not int or row["cycle"] <= 0
            or type(row.get("audit_seq")) is not int or row["audit_seq"] <= 0
            or not isinstance(row.get("audit_head"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", row["audit_head"])
            or not isinstance(row.get("counts"), dict)):
        return fail("invalid_completed_cycle")
    identity = row.get("startup_identity")
    if (not isinstance(identity, dict) or identity.get("mode") != expected_mode
            or row.get("dry_run") is not (expected_mode == "plan")):
        return fail("daemon_mode_mismatch")
    if expected_repos is not None:
        def valid_scope(names):
            return (isinstance(names, (list, tuple)) and bool(names)
                    and all(isinstance(name, str) and name not in (".", "..")
                            and re.fullmatch(r"[a-zA-Z0-9_.][a-zA-Z0-9_.-]*", name)
                            for name in names)
                    and len(set(names)) == len(names))

        if not valid_scope(expected_repos):
            return fail("invalid_repository_scope_policy")
        observed = identity.get("configured_repos")
        if not valid_scope(observed) or set(observed) != set(expected_repos):
            return fail("daemon_repository_scope_mismatch")
    if expected_mode == "execute":
        for name in ("startup_package_source_sha256", "startup_workflow_manifest_sha256",
                     "startup_boundary_policy_sha256"):
            value = identity.get(name)
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                return fail("execution_identity_missing")
        if (expected_manifest_sha256 is not None
                and identity["startup_workflow_manifest_sha256"] != expected_manifest_sha256):
            return fail("daemon_workflow_manifest_mismatch")
        if (expected_package_sha256 is not None
                and identity["startup_package_source_sha256"] != expected_package_sha256):
            return fail("daemon_package_source_mismatch")
        if (expected_boundary_policy_sha256 is not None
                and identity["startup_boundary_policy_sha256"] != expected_boundary_policy_sha256):
            return fail("daemon_boundary_policy_mismatch")
    try:
        stamp = datetime.fromisoformat(row["at"])
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            return fail("invalid_heartbeat_time")
        age = (time.time() if now is None else now) - stamp.timestamp()
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return fail("invalid_heartbeat_time")
    if not math.isfinite(age) or age < -5:
        return fail("heartbeat_from_future")
    if age > max_age:
        return fail("stale_heartbeat")
    return {"ok": True, "reason": "fresh_completed_cycle"}


def main():
    outdir = os.environ.get("TP_MM_OUTDIR", "/repo/artifacts/merge_master")
    expected = "execute" if os.environ.get("TP_MM_ALLOW_EXECUTE") == "1" else "plan"
    try:
        max_age = float(os.environ.get("TP_MM_HEARTBEAT_MAX_AGE", "900"))
    except ValueError:
        max_age = float("nan")
    repos = os.environ.get("TP_MM_REPOS", "TensorPlatform")
    expected_repos = [] if "\n" in repos or "\r" in repos else re.split(r"[ \t]+", repos.strip(" \t"))
    manifest_digest = None
    package_digest = None
    boundary_digest = None
    if expected == "execute":
        # Compare the mounted policy bytes against the daemon's startup pin.
        # A fresh report for an old policy is not evidence of current health.
        manifest = os.environ.get("TP_MM_WORKFLOW_MANIFEST", "")
        try:
            if not manifest or not Path(manifest).is_file():
                raise ValueError("manifest unavailable")
            manifest_digest = hashlib.sha256(Path(manifest).read_bytes()).hexdigest()
        except (OSError, ValueError):
            print(json.dumps({"ok": False, "reason": "workflow_manifest_unavailable"}))
            return 2
        # Reuse the daemon's source digest algorithm, not a Git HEAD proxy.
        # This verifies mounted bytes only, not running bytecode or lease ownership.
        package_digest = startup_identity(SimpleNamespace(
            execute=True, repos=expected_repos, required_check=()
        ))["startup_package_source_sha256"]
        if not package_digest:
            print(json.dumps({"ok": False, "reason": "package_source_unavailable"}))
            return 2
        # daemon.sh uses the default lexicon (no --lexicon override).
        try:
            boundary_digest = boundary_policy_identity(SimpleNamespace(lexicon=""))
        except RuntimeError:
            print(json.dumps({"ok": False, "reason": "boundary_policy_unavailable"}))
            return 2
    result = heartbeat_health(Path(outdir) / "heartbeat.json", expected_mode=expected,
                              max_age=max_age, expected_repos=expected_repos,
                              expected_manifest_sha256=manifest_digest,
                              expected_package_sha256=package_digest,
                              expected_boundary_policy_sha256=boundary_digest)
    print(json.dumps(result))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
