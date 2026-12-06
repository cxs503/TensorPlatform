"""Case-spec loading and execution.

A case spec is a JSON file (data, not code) that injects a differentiable
objective into the shared package. This is how domain cases enter the
package without any domain semantics being hardcoded here:

    {
      "name": "synthetic_quadratic",
      "dtype": "float64",
      "repo_path": null,                 // optional: added to sys.path
      "builder": {"module": "gradcheck.synthetic",
                  "fn": "quadratic_form",
                  "args": [8, 7]},       // returns (f, x0, meta)
      "h": 1e-5,
      "h_list": [1e-3, 1e-4, 1e-5, 1e-6, 1e-7],
      "threshold": 1e-6,
      "operator": null,                  // optional: {"module","fn","args"}
                                          // returns a square operator for trap 1
      "expected_zero": false             // true -> trap 3 applies (objective
                                          // invariant, gradient must be ~0)
    }

``run_case`` returns a JSON-serializable dict (zero hand-copy: every number
in a report must trace back to this dict).
"""

from __future__ import annotations

import importlib
import json
import sys
from typing import Dict, Optional

import torch

from .core import (DEFAULT_H, DEFAULT_H_LIST, DEFAULT_THRESHOLD,
                   central_fd, gradcheck, step_convergence)
from .traps import run_all_traps

__all__ = ["load_spec", "run_case", "run_spec_file"]


def _resolve(ref: Optional[Dict]):
    if ref is None:
        return None
    mod = importlib.import_module(ref["module"])
    fn = getattr(mod, ref["fn"])
    return fn(*ref.get("args", []))


def _jsonable(obj):
    """Recursively convert tensors / non-serializable values for JSON."""
    if isinstance(obj, torch.Tensor):
        return _jsonable(obj.tolist())
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    return str(obj)


def load_spec(path) -> Dict:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def run_case(spec: Dict) -> Dict:
    """Execute one case spec; returns a JSON-serializable result dict."""
    name = spec.get("name", "case")
    repo_path = spec.get("repo_path")
    if repo_path and str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))

    dtype = getattr(torch, spec.get("dtype", "float64"))
    f, x0, meta = _resolve(spec["builder"])
    x0 = x0.detach().to(dtype).contiguous()

    h = float(spec.get("h", DEFAULT_H))
    h_list = [float(v) for v in spec.get("h_list", DEFAULT_H_LIST)]
    threshold = float(spec.get("threshold", DEFAULT_THRESHOLD))

    result = gradcheck(f, x0, h=h, threshold=threshold, name=name)
    rows = step_convergence(f, x0, h_list=h_list)

    # trap 1 operator (optional)
    operator = _resolve(spec.get("operator"))
    if operator is not None:
        operator = operator.to(dtype)

    # FD floor estimate for trap 2: the minimum absolute error of the step
    # table is the truncation-floor proxy.
    abs_floor = min(r.abs_err for r in rows) if rows else None

    # optional component mask of a declared zero-gradient region (trap 3)
    zero_mask = _resolve(spec.get("zero_mask"))
    if zero_mask is not None:
        zero_mask = zero_mask.to(torch.bool)

    xt = x0.clone().requires_grad_(True)
    ad_grad = torch.autograd.grad(f(xt), xt)[0].detach()
    fd_grad = central_fd(lambda t: f(t.detach()), x0.detach(), h)

    expect_zero = bool(spec.get("expected_zero", False))
    findings = run_all_traps(
        ad_grad=ad_grad,
        fd_grad=fd_grad,
        rows=rows,
        dtype=dtype,
        operator=operator,
        abs_floor=abs_floor,
        expect_zero=expect_zero,
        zero_mask=zero_mask,
    )

    out = {
        "name": name,
        "meta": _jsonable(meta),
        "gradcheck": result.to_dict(),
        "step_table": [r.to_dict() for r in rows],
        "traps": [t.to_dict() for t in findings],
        "expected_zero": bool(spec.get("expected_zero", False)),
        "passed": bool(result.passed),
    }
    if expect_zero or zero_mask is not None:
        z = next(t for t in findings if t.trap == 3)
        out["zero_grad_ok"] = not z.flagged
    return out


def run_spec_file(path) -> Dict:
    return run_case(load_spec(path))
