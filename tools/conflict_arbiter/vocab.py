"""External YAML vocabulary loader for the conflict arbiter.

Loads ``config/conflict_arbiter/condition_vocab.yaml`` (condition tags) and
``config/conflict_arbiter/quantity_aliases.yaml`` (quantity-name buckets) as
plain data.  The module never hardcodes domain terms — everything comes from
the YAML files (C6: zero domain semantics in code).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[2] / "config" / "conflict_arbiter"


def _load_yaml(path: Path) -> dict:
    if yaml is None:
        raise RuntimeError("PyYAML is required to load vocabulary files")
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_condition_vocab(path: Optional[Path] = None) -> Dict[str, List[str]]:
    """Load condition vocabulary as ``{tag: [alias, ...]}``.

    The YAML file uses a list-of-dicts shape::

        scale:
          - {tag: model, aliases: ["model", "模型"]}
          - {tag: full_scale, aliases: ["full_scale", "prototype"]}

    Returns a flat ``{tag: [alias...]}`` map.
    """
    p = path or (DEFAULT_CONFIG_DIR / "condition_vocab.yaml")
    raw = _load_yaml(p)
    out: Dict[str, List[str]] = {}
    for _axis, entries in raw.items():
        if not isinstance(entries, list):
            continue
        for e in entries:
            if isinstance(e, dict) and "tag" in e:
                out[str(e["tag"])] = [str(a) for a in e.get("aliases", [])]
    return out


def load_quantity_aliases(path: Optional[Path] = None) -> Dict[str, List[str]]:
    """Load quantity aliases as ``{canonical: [alias, ...]}``."""
    p = path or (DEFAULT_CONFIG_DIR / "quantity_aliases.yaml")
    raw = _load_yaml(p)
    out: Dict[str, List[str]] = {}
    for e in raw.get("quantity_aliases", []):
        if isinstance(e, dict) and "canonical" in e:
            out[str(e["canonical"])] = [str(a) for a in e.get("aliases", [])]
    return out


def canonicalize_quantity(
    qname: str,
    alias_map: Optional[Dict[str, List[str]]] = None,
) -> str:
    """Map a raw quantity name to its canonical bucket (or keep it as-is).

    Matching is conservative: exact-token match always wins; substring match
    only for aliases with >=3 characters (single-letter aliases like ``v``/``u``
    would otherwise false-positive on any name containing that letter).
    """
    if not qname:
        return qname
    if alias_map is None:
        alias_map = load_quantity_aliases()
    ql = qname.lower()
    for canon, aliases in alias_map.items():
        for a in aliases:
            al = a.lower()
            if al == ql:
                return canon
            if len(al) >= 3 and al in ql:
                return canon
    return qname
