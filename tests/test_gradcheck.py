"""Tests for the shared gradient-verification package (tools/gradcheck).

Zero domain semantics: every fixture here is synthetic (quadratic forms,
linear solves, saturated responses, chain operators, nonlinear responses).
Predeclared acceptance: robust relative error of the autograd gradient
against central finite differences < 1e-6 in fp64.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest
import torch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from gradcheck import (central_fd, gradcheck, run_all_traps,  # noqa: E402
                       run_spec_file, step_convergence,
                       trap1_mechanism, trap2_near_zero,
                       trap3_zero_grad, trap4_fd_floor, trap5_dtype)
from gradcheck.synthetic import (BUILDER_REGISTRY, _chain_k,  # noqa: E402
                                 _saturated_mask, nonlinear_response,
                                 quadratic_form, saturated_response)

THRESHOLD = 1e-6


# ---------------------------------------------------------------- gradcheck

def test_gradcheck_passes_quadratic():
    f, x0, _ = quadratic_form(8, 7)
    res = gradcheck(f, x0, name="t:quadratic")
    assert res.passed
    assert res.rel_err < THRESHOLD
    assert res.dtype == "float64"


def test_gradcheck_passes_linear_solve():
    f, x0, _ = BUILDER_REGISTRY["linear_solve"]()
    res = gradcheck(f, x0, name="t:linear_solve")
    assert res.passed and res.rel_err < THRESHOLD


def test_gradcheck_passes_nonlinear():
    f, x0, _ = nonlinear_response(8, 23)
    res = gradcheck(f, x0, name="t:nonlinear")
    assert res.passed and res.rel_err < THRESHOLD


def test_gradcheck_catches_wrong_gradient():
    """A deliberately wrong AD gradient must FAIL the check."""
    f, x0, _ = quadratic_form(6, 5)
    xt = x0.clone().requires_grad_(True)
    good = torch.autograd.grad(f(xt), xt)[0].detach()
    bad = good.clone()
    bad[0] += 1.0  # O(1) corruption
    res = gradcheck(f, x0, name="t:corrupted", ad_grad=bad)
    assert not res.passed
    assert res.rel_err >= THRESHOLD


def test_central_fd_matches_analytic_quadratic():
    """Central FD of a quadratic is exact up to rounding."""
    f, x0, _ = quadratic_form(5, 3)
    xt = x0.clone().requires_grad_(True)
    ad = torch.autograd.grad(f(xt), xt)[0].detach()
    fd = central_fd(f, x0, 1e-5)
    assert (ad - fd).abs().max().item() < 1e-9


# ------------------------------------------------------- step convergence

def test_step_convergence_order_two():
    """In the truncation-dominated regime the local order is ~2."""
    f, x0, _ = nonlinear_response(8, 23)
    rows = step_convergence(f, x0, h_list=[1e-3, 1e-4, 1e-5])
    orders = [r.order for r in rows if r.order is not None]
    assert orders, "no orders computed"
    assert all(o > 1.5 for o in orders), orders


def test_step_convergence_locates_floor():
    """The V-shape: error falls ~O(h^2) then rises toward the floor."""
    f, x0, _ = nonlinear_response(8, 23)
    rows = step_convergence(f, x0, h_list=[1e-3, 1e-4, 1e-5, 1e-6, 1e-7])
    rels = [r.rel_err for r in rows]
    imin = rels.index(min(rels))
    assert 0 < imin < len(rels) - 1, "minimum must be interior (V-shape)"
    finding = trap4_fd_floor(rows)
    assert finding.flagged, "rounding floor must be detected"
    assert finding.evidence["optimal_h"] == rows[imin].h


# ------------------------------------------------------------------ traps

def test_trap1_mechanism_flagged():
    k_mech = _chain_k(12, 1.0, fixed_ends=False, eps=1e-12)
    finding = trap1_mechanism(k_mech)
    assert finding.flagged
    assert finding.evidence["cond"] > 1e6


def test_trap1_wellposed_not_flagged():
    k_ok = _chain_k(12, 1.0, fixed_ends=True)
    finding = trap1_mechanism(k_ok)
    assert not finding.flagged
    assert finding.evidence["cond"] < 1e6


def test_trap2_near_zero_uses_absolute_error():
    """Near-zero gradient: strict rel err is ill-conditioned, the absolute
    error at the FD floor must NOT be flagged as a failure."""
    ad = torch.tensor([1.0, 4.4e-7], dtype=torch.float64)
    fd = ad.clone()
    fd[1] += 1.6e-10  # at the FD truncation level
    finding = trap2_near_zero(ad, fd, abs_floor=1.6e-10)
    assert not finding.flagged
    # strict rel err ~ 1.6e-10/4.4e-7 = 3.6e-4: ill-conditioned, while the
    # absolute error is at the FD floor -> not a failure
    assert 1e-4 < finding.evidence["rel_err_nonzero"] < 1e-2
    assert finding.evidence["abs_err"] == pytest.approx(1.6e-10, rel=1e-3)


def test_trap2_real_discrepancy_flagged():
    ad = torch.tensor([1.0, 4.4e-7], dtype=torch.float64)
    fd = ad.clone()
    fd[1] += 1e-5  # far above the FD floor
    finding = trap2_near_zero(ad, fd, abs_floor=1.6e-10)
    assert finding.flagged


def test_trap3_declared_zero_region_ok():
    f, x0, meta = saturated_response(8, 13)
    xt = x0.clone().requires_grad_(True)
    ad = torch.autograd.grad(f(xt), xt)[0].detach()
    fd = central_fd(f, x0, 1e-5)
    mask = _saturated_mask(8, 13)
    finding = trap3_zero_grad(ad, fd, zero_mask=mask)
    assert not finding.flagged
    assert finding.evidence["n_zero_components"] == int(mask.sum())


def test_trap3_violation_flagged():
    ad = torch.tensor([0.0, 0.0, 1e-3], dtype=torch.float64)
    fd = ad.clone()
    mask = torch.tensor([True, True, True])
    finding = trap3_zero_grad(ad, fd, zero_mask=mask)
    assert finding.flagged


def test_trap3_not_applicable_without_declaration():
    ad = torch.tensor([1.0, 2.0], dtype=torch.float64)
    finding = trap3_zero_grad(ad, ad.clone())
    assert not finding.flagged
    assert "not applicable" in finding.detail


def test_trap5_fp32_flagged():
    assert trap5_dtype(torch.float32).flagged
    assert not trap5_dtype(torch.float64).flagged


# ------------------------------------------------------------- case specs

CASES_DIR = REPO_ROOT / "tools" / "gradcheck" / "cases"


@pytest.mark.parametrize("spec_name", sorted(p.name for p in CASES_DIR.glob("*.json")))
def test_case_specs_pass(spec_name):
    res = run_spec_file(CASES_DIR / spec_name)
    assert res["passed"], (spec_name, res["gradcheck"])
    assert res["gradcheck"]["rel_err"] < THRESHOLD
    assert res["gradcheck"]["dtype"] == "float64"
    # trap panel present, five findings in order
    assert [t["trap"] for t in res["traps"]] == [1, 2, 3, 4, 5]


def test_mechanism_case_flags_trap1():
    res = run_spec_file(CASES_DIR / "synthetic_chain_mechanism.json")
    t1 = next(t for t in res["traps"] if t["trap"] == 1)
    assert t1["flagged"]
    res_ok = run_spec_file(CASES_DIR / "synthetic_chain_wellposed.json")
    t1_ok = next(t for t in res_ok["traps"] if t["trap"] == 1)
    assert not t1_ok["flagged"]


def test_saturated_case_zero_region_ok():
    res = run_spec_file(CASES_DIR / "synthetic_saturated.json")
    assert res["zero_grad_ok"] is True


def test_result_is_json_serializable():
    res = run_spec_file(CASES_DIR / "synthetic_quadratic.json")
    json.dumps(res)  # must not raise


# ------------------------------------------------------------------- CLI

def test_cli_selftest():
    proc = subprocess.run(
        [sys.executable, "-m", "gradcheck", "selftest"],
        cwd=str(REPO_ROOT / "tools"),
        capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["all_passed"]
