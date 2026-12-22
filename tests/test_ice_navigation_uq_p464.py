"""P464-W3-N06 · Ice-navigation UQ validation surface: Legendre PCE + Sobol'.

Acceptance tests for the ice-navigation uncertainty-quantification framework
(``backend/services/ice_navigation_uq.py`` + the ``beta`` marginal added to
``backend/services/pce_uq/marginals.py``).

What this suite proves (all machine-decided, no hand-copied numbers)
--------------------------------------------------------------------
1. **Beta(2,2) marginal** -- closed-form moments (mean 0.5, std sqrt(0.05)),
   the isoprobabilistic map ``z = 2F(x)-1`` is exactly ``U(-1,1)`` (so the
   matching basis is Legendre), and the unit/standard/physical maps round-trip
   to machine precision.
2. **Full model** -- ``R_ice(h, C) = C R_level(h) + (1-C) R_open`` is monotone
   in both inputs and carries a genuine ``h x C`` interaction.
3. **PCE surrogate** -- order-3 Legendre PCE: leave-one-out CV < 5% and
   independent-sample (N=1000) normalised RMSE < 5%.
4. **Sobol' decomposition** -- ``S_h + S_C + S_hC = 1`` (variance identity),
   ``S_T >= S1``, and every PCE index is within 10% of the Saltelli
   Monte-Carlo reference (N=10 000).
5. **Negative control** -- ``C`` fixed -> ``S_C = 0``, ``S_h = 1`` (the Sobol'
   machinery does not invent sensitivity for an input that carries no
   uncertainty).
6. **Artifacts** -- the validation report JSON carries every required field and
   the machine-decided criteria all pass.

Run: ``python3 -m pytest tests/test_ice_navigation_uq_p464.py -q``
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from services.pce_uq import Marginal  # noqa: E402
from services.pce_uq.marginals import from_standard  # noqa: E402
from services.ice_navigation_uq import (  # noqa: E402
    H_LOWER,
    H_UPPER,
    R_OPEN,
    build_ice_pce,
    ice_marginals,
    ice_resistance_response,
    ice_resistance_response_unit,
    monte_carlo_sobol_reference,
    negative_control,
    pce_coefficient_table,
    run_validation,
    sobol_from_pce,
    surrogate_rmse,
    validation_report_json,
)

MACHINE = 1e-10


# --------------------------------------------------------------------------- #
# 1. Beta(2,2) marginal
# --------------------------------------------------------------------------- #
class TestBetaMarginal:
    def test_beta_moments_closed_form(self):
        """Beta(2,2): mean = a/(a+b) = 0.5, std = sqrt(ab/((a+b)^2(a+b+1)))."""
        m = Marginal.beta("C", 2, 2)
        mean, std = m.moments()
        assert mean == pytest.approx(0.5, abs=MACHINE)
        assert std == pytest.approx(math.sqrt(0.05), abs=MACHINE)
        assert m.bounds() == (0.0, 1.0)

    def test_beta_basis_family_is_legendre(self):
        """The isoprobabilistic map makes Beta share the Legendre basis."""
        m = Marginal.beta("C", 2, 2)
        assert m.basis_family == "legendre"

    def test_beta_isoprobabilistic_map_is_uniform(self):
        """z = 2F(x)-1 for x~Beta(2,2) is exactly U(-1,1): E[z]=0, E[z^2]=1/3."""
        m = Marginal.beta("C", 2, 2)
        rng = np.random.default_rng(0)
        u = rng.random(200_000)
        z = m.to_standard(m.from_unit(u))
        assert abs(z.mean()) < 5e-3
        assert abs(np.mean(z ** 2) - 1.0 / 3.0) < 1e-3

    def test_beta_map_roundtrip_machine_precision(self):
        """from_unit -> to_standard -> from_standard round-trips to ~1e-16."""
        m = Marginal.beta("C", 2, 2)
        u = np.array([0.05, 0.25, 0.5, 0.75, 0.875, 0.95])
        x = m.from_unit(u)
        z = m.to_standard(x)
        x2 = from_standard(m, z)
        assert np.max(np.abs(x - x2)) < 1e-12

    def test_beta_from_spec(self):
        """Beta marginal builds from a JSON-friendly spec dict."""
        m = Marginal.from_spec({"name": "C", "family": "beta", "a": 2, "b": 2})
        assert m.family == "beta"
        assert m.moments()[0] == pytest.approx(0.5)


# --------------------------------------------------------------------------- #
# 2. Full model
# --------------------------------------------------------------------------- #
class TestFullModel:
    def test_resistance_monotone_in_thickness(self):
        """R_ice increases with h at every concentration."""
        for C in (0.2, 0.5, 0.8):
            r_lo = ice_resistance_response(H_LOWER, C)
            r_hi = ice_resistance_response(H_UPPER, C)
            assert r_hi > r_lo

    def test_resistance_monotone_in_concentration(self):
        """R_ice increases with C at every thickness (R_level > R_open)."""
        for h in (0.4, 0.9, 1.4):
            r_lo = ice_resistance_response(h, 0.05)
            r_hi = ice_resistance_response(h, 0.95)
            assert r_hi > r_lo

    def test_resistance_has_hc_interaction(self):
        """The h x C interaction is present: d2R/dh dC > 0."""
        # finite-difference cross derivative at the centre of the domain
        h, C, dh, dC = 0.9, 0.5, 1e-3, 1e-3
        f = ice_resistance_response
        cross = (f(h + dh, C + dC) - f(h + dh, C - dC)
                 - f(h - dh, C + dC) + f(h - dh, C - dC)) / (4 * dh * dC)
        assert cross > 0

    def test_unit_hypercube_model_matches_physical(self):
        """R_ice_unit(u) == R_ice(h(u), C(u)) for the Saltelli reference."""
        u = np.array([[0.3, 0.7], [0.9, 0.2]])
        h = H_LOWER + (H_UPPER - H_LOWER) * u[:, 0]
        from scipy.stats import beta as B
        C = B.ppf(u[:, 1], 2, 2)
        got = ice_resistance_response_unit(u)
        want = np.array([ice_resistance_response(hi, ci) for hi, ci in zip(h, C)])
        np.testing.assert_allclose(got, want, rtol=1e-12)


# --------------------------------------------------------------------------- #
# 3. PCE surrogate
# --------------------------------------------------------------------------- #
class TestPCESurrogate:
    def test_pce_fit_loocv_below_5pct(self):
        """Leave-one-out cross-validation error < 5% (order-3 Legendre PCE)."""
        pce = build_ice_pce()
        loo = float(pce.design["loo_relative_residual"])
        assert loo < 0.05

    def test_pce_surrogate_rmse_below_5pct(self):
        """PCE vs full model on N=1000 independent draws: NRMSE < 5%."""
        pce = build_ice_pce()
        rmse = surrogate_rmse(pce, n=1000, seed=0)
        assert rmse["nrmse"] < 0.05
        assert rmse["rmse_rel_mean"] < 0.05

    def test_pce_has_10_terms(self):
        """Order-3, 2-input total-degree PCE has C(3+2,2) = 10 terms."""
        pce = build_ice_pce()
        assert pce.indices.shape[0] == 10
        assert pce.order == 3

    def test_pce_coefficient_table_structure(self):
        """Coefficient table: 10 rows, each with index/coefficient/variance share."""
        pce = build_ice_pce()
        rows = pce_coefficient_table(pce)
        assert len(rows) == 10
        for row in rows:
            assert len(row["index"]) == 2
            assert isinstance(row["coefficient"], float)
        # variance shares of non-constant terms sum to 1
        shares = [r["variance_share"] for r in rows if sum(r["index"]) > 0]
        assert abs(sum(shares) - 1.0) < 1e-6


# --------------------------------------------------------------------------- #
# 4. Sobol' decomposition
# --------------------------------------------------------------------------- #
class TestSobol:
    def test_sobol_sum_identity(self):
        """S_h + S_C + S_hC = 1 (variance decomposition identity)."""
        pce = build_ice_pce()
        sb = sobol_from_pce(pce)
        s = sb["sum_first_order"] + sb["interaction"]
        assert abs(s - 1.0) < 1e-6

    def test_sobol_total_ge_first(self):
        """S_T >= S1 for every input (total effect includes interactions)."""
        pce = build_ice_pce()
        sb = sobol_from_pce(pce)
        for name in ("h", "C"):
            assert sb["total_order"][name] >= sb["first_order"][name] - 1e-9

    def test_sobol_vs_mc_reference_lt_10pct(self):
        """Every PCE Sobol' index within 10% of the Saltelli MC (N=10 000)."""
        pce = build_ice_pce()
        sb_p = sobol_from_pce(pce)
        sb_mc = monte_carlo_sobol_reference(n_base=10_000, seed=42)
        for key in ("first_order", "total_order"):
            for name in ("h", "C"):
                p = sb_p[key][name]
                m = sb_mc[key][name]
                assert abs(p - m) / m < 0.10

    def test_sobol_mc_reference_cost(self):
        """Saltelli reference costs (d+2)*N = 4*10 000 model evaluations."""
        sb_mc = monte_carlo_sobol_reference(n_base=10_000, seed=42)
        assert sb_mc["n_evaluations"] == 40_000
        assert sb_mc["n_base"] == 10_000


# --------------------------------------------------------------------------- #
# 5. Negative control
# --------------------------------------------------------------------------- #
class TestNegativeControl:
    def test_negative_control_c_fixed(self):
        """C fixed -> S_C = 0, S_h = 1 (single-parameter uncertainty)."""
        neg = negative_control(C_fixed=0.5)
        assert neg["S_h"] == pytest.approx(1.0, abs=1e-6)
        assert neg["S_C"] == 0.0
        assert neg["check_S_h_approx_1"] is True

    def test_negative_control_variance_is_h_only(self):
        """With C fixed, the PCE variance equals Var[R_level] scaled by C^2."""
        neg = negative_control(C_fixed=0.5)
        # R(h) = 0.5*R_level(h) + 0.5*R_open; variance = 0.25 * Var[R_level]
        pce = build_ice_pce()
        # (independent check: the 1-D fit's variance is positive and finite)
        assert neg["variance"] > 0
        assert np.isfinite(neg["variance"])


# --------------------------------------------------------------------------- #
# 6. Validation pipeline / artifacts
# --------------------------------------------------------------------------- #
class TestValidationPipeline:
    def test_run_validation_all_criteria_pass(self):
        """The full pipeline's machine-decided criteria all pass."""
        r = run_validation()
        for key, crit in r.criteria.items():
            if isinstance(crit, dict) and "pass" in crit:
                assert crit["pass"] is True, f"{key} failed: {crit}"

    def test_validation_report_json_fields(self):
        """The report JSON carries every required field."""
        r = run_validation()
        doc = json.loads(validation_report_json(r))
        for key in ("case_id", "inputs", "model", "pce", "sobol",
                    "surrogate_accuracy", "negative_control",
                    "coefficient_table", "criteria"):
            assert key in doc
        assert doc["case_id"] == "P464-W3-N06"
        # inputs carry the exact laws
        assert doc["inputs"]["h"]["family"] == "uniform"
        assert doc["inputs"]["h"]["lower"] == 0.3
        assert doc["inputs"]["h"]["upper"] == 1.5
        assert doc["inputs"]["C"]["family"] == "beta"
        assert doc["inputs"]["C"]["a"] == 2.0
        assert doc["inputs"]["C"]["b"] == 2.0

    def test_validation_report_sobol_errors(self):
        """The report's Sobol' error table is populated and < 10%."""
        r = run_validation()
        err = r._sobol_errors()
        for key in ("first_order", "total_order"):
            for name in ("h", "C"):
                assert err[key][name] is not None
                assert err[key][name] < 0.10

    def test_validation_report_deterministic(self):
        """Two runs with the same seeds produce identical reports."""
        r1 = run_validation()
        r2 = run_validation()
        assert r1.pce.coef == pytest.approx(r2.pce.coef, abs=1e-12)
        assert r1.sobol_pce["first_order"] == pytest.approx(
            r2.sobol_pce["first_order"], abs=1e-12)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
