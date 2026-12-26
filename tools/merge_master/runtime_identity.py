"""Read-only startup identity for the existing Merge Master daemon.

A checkout revision and source digest are observations, not deployment,
credential, lease, or merge authorization. Keep the snapshot fixed for the
process lifetime so a checkout updated under a running process is not
misreported as a restarted worker.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def _raise_walk_error(error):
    raise error


def startup_identity(args, package_dir=None):
    package = Path(package_dir or Path(__file__).resolve().parent).resolve()
    revision = None
    try:
        result = subprocess.run(
            ["git", "-C", str(package), "rev-parse", "--verify", "HEAD"],
            capture_output=True, text=True, timeout=5, check=True,
        )
        candidate = result.stdout.strip()
        if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", candidate):
            revision = candidate
    except (OSError, subprocess.SubprocessError, UnicodeError):
        pass
    files = {}
    source_error = None
    digest = None
    try:
        # rglob does not descend into symlinked directories. A linked Python
        # subpackage could otherwise execute code absent from the digest.
        for root, dirs, names in os.walk(package, followlinks=False,
                                         onerror=_raise_walk_error):
            root = Path(root)
            for name in dirs:
                if (root / name).is_symlink():
                    raise ValueError("symlinked source directory")
            for name in names:
                if not name.endswith(".py"):
                    continue
                path = root / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError("non-regular source")
                files[path.relative_to(package).as_posix()] = hashlib.sha256(
                    path.read_bytes()).hexdigest()
        if not files:
            raise ValueError("empty package")
        digest = hashlib.sha256(json.dumps(
            files, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")).hexdigest()
    except (OSError, ValueError) as exc:
        source_error = type(exc).__name__
        files = {}
    manifest = getattr(args, "workflow_manifest", "")
    manifest_digest = None
    manifest_error = None
    if manifest:
        try:
            manifest_digest = hashlib.sha256(Path(manifest).read_bytes()).hexdigest()
        except OSError as exc:
            manifest_error = type(exc).__name__
    return {
        "schema": "tp.merge_master.startup_identity/v1",
        "checkout_revision": revision,
        "startup_package_source_sha256": digest,
        "startup_package_file_count": len(files),
        "source_error": source_error,
        "mode": "execute" if args.execute else "plan",
        "configured_repos": list(args.repos),
        "configured_required_checks": list(args.required_check or ()),
        "startup_workflow_manifest_sha256": manifest_digest,
        "manifest_error": manifest_error,
    }


def require_live_source_identity(args, expected_digest, package_dir=None):
    """Refuse a live cycle if the mounted Python package no longer matches startup.

    This is a disk-content check, not proof of imported bytecode, a live lease,
    or an atomic guarantee against concurrent checkout edits during a cycle.
    An unrelated repository commit does not invalidate an unchanged package.
    """
    if not isinstance(expected_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_digest):
        raise RuntimeError("live daemon startup source identity unavailable")
    current = startup_identity(args, package_dir)
    if current["startup_package_source_sha256"] != expected_digest:
        raise RuntimeError("live daemon package source changed or unreadable; restart from verified checkout")


def _boundary_policy_digest(scanner_path, lexicon_sha):
    """Hash the scanner source and the exact lexicon bytes it parsed."""
    if not isinstance(lexicon_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", lexicon_sha):
        raise ValueError("invalid boundary policy identity")
    scanner_sha = hashlib.sha256(Path(scanner_path).read_bytes()).hexdigest()
    return hashlib.sha256(json.dumps(
        {"scanner_sha256": scanner_sha, "lexicon_sha256": lexicon_sha},
        sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()


def boundary_policy_identity(args):
    """Observe the scanner and lexicon used by the existing boundary gate."""
    from . import gates

    try:
        scanner = gates._import_scanner()
        lexicon = scanner.resolve_lexicon(getattr(args, "lexicon", "") or None,
                                          gates._REPO_ROOT)
        return _boundary_policy_digest(scanner.__file__, lexicon.sha256)
    except Exception:
        raise RuntimeError("live daemon boundary policy identity unavailable") from None


def require_live_boundary_identity(args, expected_digest):
    """Reject drift at cycle boundaries, not an atomic runtime attestation."""
    if (not isinstance(expected_digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_digest)):
        raise RuntimeError("live daemon startup boundary identity unavailable")
    if boundary_policy_identity(args) != expected_digest:
        raise RuntimeError("live daemon boundary policy changed; restart after review")
