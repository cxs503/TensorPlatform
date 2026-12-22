"""Semver-style version algebra for artifact lineage auditing.

Zero domain semantics: pure version parsing + constraint satisfaction.

Constraint families (all deterministic, no network, no I/O):
  - exact:    "1.2.3"
  - caret:    "^1.2.3"   compatible-with on the breaking axis
  - tilde:    "~1.2.3"   same major.minor, >= given
  - wildcard: "1.2.*", "1.*", "*"
  - range:    ">=1.2.0, <2.0.0"   comma-separated comparators (>=, >, <=, <, ==)

A constraint is normalized to a list of (op, Version) comparators;
satisfaction = all comparators hold.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple

__all__ = [
    "Version",
    "VersionError",
    "parse_version",
    "parse_constraint",
    "satisfies",
]

_OPS = (">=", "<=", "==", ">", "<")


class VersionError(ValueError):
    """Raised on malformed version or constraint strings."""


@dataclass(frozen=True, order=True)
class Version:
    """Strict MAJOR.MINOR.PATCH triple (no pre-release suffixes)."""

    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, s: str) -> "Version":
        m = re.fullmatch(r"\s*(\d+)\.(\d+)\.(\d+)\s*", s)
        if not m:
            raise VersionError(f"invalid version: {s!r}")
        return cls(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    def as_tuple(self) -> Tuple[int, int, int]:
        return (self.major, self.minor, self.patch)

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


def parse_version(s: str) -> Version:
    return Version.parse(s)


def _caret(v: Version) -> List[Tuple[str, Version]]:
    if v.major > 0:
        upper = Version(v.major + 1, 0, 0)
    elif v.minor > 0:
        upper = Version(0, v.minor + 1, 0)
    else:
        upper = Version(0, 0, v.patch + 1)
    return [(">=", v), ("<", upper)]


def _tilde(v: Version) -> List[Tuple[str, Version]]:
    return [(">=", v), ("<", Version(v.major, v.minor + 1, 0))]


def _wildcard(spec: str) -> List[Tuple[str, Version]]:
    m = re.fullmatch(r"\s*(\d+)\.(\d+)\.\*\s*", spec)
    if m:
        M, mnr = int(m.group(1)), int(m.group(2))
        return [(">=", Version(M, mnr, 0)), ("<", Version(M, mnr + 1, 0))]
    m = re.fullmatch(r"\s*(\d+)\.\*\s*", spec)
    if m:
        M = int(m.group(1))
        return [(">=", Version(M, 0, 0)), ("<", Version(M + 1, 0, 0))]
    if re.fullmatch(r"\s*\*\s*", spec):
        return []
    raise VersionError(f"invalid wildcard constraint: {spec!r}")


def _range(spec: str) -> List[Tuple[str, Version]]:
    out: List[Tuple[str, Version]] = []
    for tok in spec.split(","):
        tok = tok.strip()
        if not tok:
            continue
        m = re.fullmatch(r"(>=|<=|==|>|<)\s*(\d+\.\d+\.\d+)", tok)
        if not m:
            raise VersionError(f"invalid comparator: {tok!r}")
        out.append((m.group(1), Version.parse(m.group(2))))
    if not out:
        raise VersionError(f"empty constraint: {spec!r}")
    return out


def parse_constraint(spec: str) -> List[Tuple[str, Version]]:
    """Normalize any supported constraint family to comparators."""
    s = spec.strip()
    if s.startswith("^"):
        return _caret(Version.parse(s[1:]))
    if s.startswith("~"):
        return _tilde(Version.parse(s[1:]))
    if "*" in s:
        return _wildcard(s)
    if s[0] in "><=":
        return _range(s)
    if re.fullmatch(r"\d+\.\d+\.\d+", s):
        return [("==", Version.parse(s))]
    raise VersionError(f"unrecognized constraint: {spec!r}")


def satisfies(version: Version, spec: str) -> bool:
    """True iff ``version`` satisfies constraint ``spec``."""
    for op, bound in parse_constraint(spec):
        v, b = version.as_tuple(), bound.as_tuple()
        if op == ">=" and not v >= b:
            return False
        if op == ">" and not v > b:
            return False
        if op == "<=" and not v <= b:
            return False
        if op == "<" and not v < b:
            return False
        if op == "==" and not v == b:
            return False
    return True
