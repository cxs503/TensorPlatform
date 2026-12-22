"""Synthetic test factories for the rerun determinism gate.

Zero domain semantics: every "test" here is a synthetic, reproducible callable
that produces a JSON-serialisable payload.  The *flaky* factories are
**deterministically flaky** -- they use no wall-clock randomness, so the gate's
own test suite is reproducible, yet the payload varies across reruns in a known
way so the gate reliably observes the instability.

Kinds
-----
* ``deterministic``   -- returns the same payload on every run (stable).
* ``flaky_counter``   -- deviates every ``flaky_every``-th run (stable base,
  periodic deviation).
* ``flaky_seed``      -- each run draws from a fixed-seed RNG advanced by the
  run index (continuous, all-distinct values).
* ``flaky_raise``     -- raises on every ``flaky_every``-th run (a failing run
  is a deviation from any passing run).
"""
from __future__ import annotations

import json
import random
from typing import Any, Callable, Mapping

from .core import canonical_json


def make_synthetic_test(spec: Mapping[str, Any]) -> Callable[[], Any]:
    """Build a zero-arg runner from a synthetic spec (see module docstring)."""
    kind = spec["kind"]
    tag = spec.get("tag", "synth")

    if kind == "deterministic":
        base = spec.get("payload", {"value": 1.0})
        frozen = json.loads(canonical_json(base))

        def run() -> Any:
            # fresh deep copy each run -> independent, but bit-identical
            return json.loads(canonical_json(frozen))

        return run

    if kind == "flaky_counter":
        base = float(spec.get("base", 1.0))
        delta = float(spec.get("delta", 0.5))
        every = int(spec.get("flaky_every", 2))
        state = {"n": 0}

        def run() -> Any:
            state["n"] += 1
            v = base + (delta if state["n"] % every == 0 else 0.0)
            return {"value": v, "tag": tag}

        return run

    if kind == "flaky_seed":
        seed = int(spec.get("seed", 1234))
        base = float(spec.get("base", 1.0))
        spread = float(spec.get("spread", 1.0))
        state = {"n": 0}

        def run() -> Any:
            state["n"] += 1
            rng = random.Random(seed + state["n"])
            v = base + rng.uniform(0.0, spread)
            return {"value": v, "tag": tag}

        return run

    if kind == "flaky_raise":
        base = float(spec.get("base", 1.0))
        every = int(spec.get("flaky_every", 2))
        state = {"n": 0}

        def run() -> Any:
            state["n"] += 1
            if state["n"] % every == 0:
                raise RuntimeError(f"synthetic transient failure (run {state['n']})")
            return {"value": base, "tag": tag}

        return run

    raise ValueError(f"unknown synthetic kind '{kind}'")


def load_suite(config_path: str) -> dict:
    """Load a synthetic suite config (JSON) -> {meta, tests:[spec,...]}."""
    with open(config_path, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    return cfg
