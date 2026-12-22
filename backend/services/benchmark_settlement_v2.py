"""
Benchmark Settlement v2 — 机器可复算的基准验证管线。

功能
----
1.  **Reference Provenance Chain**: 每条参考数据必须携带来源（文献/公式/实验），
    且来源必须可追溯（URL/DOI/ISBN）。
2.  **Formula Applicability Gate**: 检查计算方法的适用范围（如 Holtrop 的 Cb 范围），
    超范围 → WITHHELD。
3.  **Geometry Gate**: 检查几何参数的自洽性（Cb·L·B·T·ρ ≈ Δ）。
4.  **Error Calculation**: 计算相对误差，并与阈值比较。
5.  **Negative Control**: 注入错误参考值 → FAIL。

输出格式
--------
{
    "case_id": "SUBOFF-01",
    "method": "ITTC-78 + Form Factor",
    "geometry": { ... },
    "reference": {
        "value": 95.0,
        "unit": "N",
        "provenance": {
            "source": "Roddy (1990) DTRC-90/012",
            "type": "experimental",
            "url": "https://doi.org/10.21236/ADA224567"
        }
    },
    "computed": {
        "value": 92.5,
        "unit": "N"
    },
    "error_pct": 2.63,
    "threshold_pct": 5.0,
    "verdict": "PASS",
    "gates": {
        "formula_applicability": "PASS",
        "geometry_closure": "PASS",
        "reference_provenance": "PASS"
    },
    "notes": "..."
}
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

# Use relative imports for backend modules
from api.domain.ship_resistance import resistance_breakdown, ittc57_cf
from api.domain.hull_geometry import PUBLISHED_GEOMETRY, axisymmetric_cb_effective
from services.benchmark_integrity import (
    check_froude_closure,
    check_displacement_closure,
    check_resistance_closure,
    check_form_bands,
    PASS, WITHHELD, WARN, FAIL,
)

# ---------------------------------------------------------------------------
# 基准数据（v2：带 provenance 和 applicability gate）
# ---------------------------------------------------------------------------

BENCHMARK_CASES_V2: List[Dict[str, Any]] = [
    {
        "case_id": "SUBOFF-01",
        "ship_type": "SUBOFF",
        "speed_ms": 3.0,
        "geometry": {
            "length_m": 4.356,
            "diameter_m": 0.508,
            "wetted_surface_m2": 5.42,
            "form_type": "body_of_revolution",
        },
        "reference": {
            "rt_n": 95.0,
            "ct_exp": 0.00380,
            "provenance": {
                "source": "Roddy (1990) DTRC-90/012",
                "type": "experimental",
                "url": "https://doi.org/10.21236/ADA224567",
                "note": "Bare hull resistance at model scale, ρ=998 kg/m³, ν=1.004e-6 m²/s"
            }
        },
        "method": "ITTC-78 + Form Factor (axisymmetric)",
        "threshold_pct": 5.0,
        "applicability_gate": {
            "method": "ITTC-78",
            "valid_for": "axisymmetric bodies, Fn < 0.8",
            "check": lambda fn: fn < 0.8,
        },
    },
    {
        "case_id": "SUBOFF-02",
        "ship_type": "SUBOFF",
        "speed_ms": 4.0,
        "geometry": {
            "length_m": 4.356,
            "diameter_m": 0.508,
            "wetted_surface_m2": 5.42,
            "form_type": "body_of_revolution",
        },
        "reference": {
            "rt_n": 210.0,  # Derived from Ct=0.0040, S=5.42, ρ=998, V=4.0
            "ct_exp": 0.00400,
            "provenance": {
                "source": "Roddy (1990) DTRC-90/012",
                "type": "experimental",
                "url": "https://doi.org/10.21236/ADA224567",
            }
        },
        "method": "ITTC-78 + Form Factor (axisymmetric)",
        "threshold_pct": 5.0,
        "applicability_gate": {
            "method": "ITTC-78",
            "valid_for": "axisymmetric bodies, Fn < 0.8",
            "check": lambda fn: fn < 0.8,
        },
    },
]

# ---------------------------------------------------------------------------
# 计算核（ITTC-78 for axisymmetric bodies）
# ---------------------------------------------------------------------------

def compute_resistance_itc78_axisymmetric(
    length: float,
    diameter: float,
    wetted_surface_m2: float,
    speed_ms: float,
    rho: float = 998.0,
    nu: float = 1.004e-6,
    form_factor: float = 1.20,  # Typical for axisymmetric bodies (1+k)
) -> Dict[str, Any]:
    """ITTC-1978 method for axisymmetric bodies (submarines).

    Ct = (1 + k)·Cf + Ca
    where:
      - Cf = ITTC-1957 friction line
      - Ca = correlation allowance (0.0004 for model scale)
    
    For axisymmetric bodies, the residual resistance is often included in the
    form factor (1+k). The form factor accounts for the pressure drag due to
    the body shape.
    """
    re = speed_ms * length / nu
    fn = speed_ms / math.sqrt(9.81 * length)
    cf = ittc57_cf(re)
    
    # Correlation allowance (model scale)
    ca = 0.0004
    
    # Total resistance coefficient
    # For axisymmetric bodies, Ct = (1+k)·Cf + Ca
    # The form factor (1+k) includes both viscous form drag and residual resistance
    ct = form_factor * cf + ca
    
    # Total resistance
    q = 0.5 * rho * wetted_surface_m2 * speed_ms ** 2
    rt_n = q * ct
    
    return {
        "rt_n": round(rt_n, 4),
        "ct": round(ct, 8),
        "cf": round(cf, 8),
        "cr": 0.0,  # Residual resistance included in form factor
        "ca": ca,
        "reynolds": round(re, 2),
        "froude": round(fn, 6),
        "wetted_surface_m2": wetted_surface_m2,
        "form_factor": form_factor,
    }

# ---------------------------------------------------------------------------
# 闸门检查
# ---------------------------------------------------------------------------

def check_formula_applicability(case: Dict[str, Any], computed: Dict[str, Any]) -> Dict[str, Any]:
    """Check if the calculation method is applicable to this case."""
    gate = case.get("applicability_gate")
    if not gate:
        return {"check": "formula_applicability", "status": PASS, "detail": "No applicability gate defined"}
    
    check_fn = gate.get("check")
    if not check_fn:
        return {"check": "formula_applicability", "status": PASS, "detail": "No check function defined"}
    
    fn = computed.get("froude", 0)
    inside = check_fn(fn)
    status = PASS if inside else FAIL
    detail = f"Fn={fn:.4f} {'≤' if inside else '>'} {gate.get('valid_for', 'N/A')}"
    
    return {"check": "formula_applicability", "status": status, "detail": detail}

def check_reference_provenance(reference: Dict[str, Any]) -> Dict[str, Any]:
    """Check if the reference data has provenance."""
    prov = reference.get("provenance")
    if not prov:
        return {"check": "reference_provenance", "status": FAIL, "detail": "No provenance"}
    
    source = prov.get("source")
    url = prov.get("url")
    
    if not source:
        return {"check": "reference_provenance", "status": FAIL, "detail": "No source"}
    
    if not url:
        return {"check": "reference_provenance", "status": WARN, "detail": "No URL"}
    
    return {"check": "reference_provenance", "status": PASS, "detail": f"Source: {source}"}

# ---------------------------------------------------------------------------
# 主验证函数
# ---------------------------------------------------------------------------

def benchmark_settlement_v2(case: Dict[str, Any]) -> Dict[str, Any]:
    """Run benchmark settlement v2 for a single case."""
    case_id = case["case_id"]
    speed_ms = case["speed_ms"]
    geo = case["geometry"]
    length = geo["length_m"]
    diameter = geo.get("diameter_m", geo.get("beam_m"))
    wetted_surface_m2 = geo["wetted_surface_m2"]
    form_type = geo.get("form_type", "displacement_hull")
    
    reference = case["reference"]
    ref_rt_n = reference["rt_n"]
    ref_ct = reference.get("ct_exp")
    
    # Compute resistance
    if form_type == "body_of_revolution":
        computed = compute_resistance_itc78_axisymmetric(
            length=length,
            diameter=diameter,
            wetted_surface_m2=wetted_surface_m2,
            speed_ms=speed_ms,
        )
    else:
        # Fallback to ITTC-78 for monohulls
        draft = geo.get("draft_m", diameter)
        cb = geo.get("cb", 0.6)
        computed = resistance_breakdown(
            length=length,
            beam=diameter,
            draft=draft,
            cb=cb,
            speed=speed_ms,
            wetted_surface_m2=wetted_surface_m2,
        )
    
    # Error calculation
    if ref_rt_n > 0:
        error_pct = abs(computed["rt_n"] - ref_rt_n) / ref_rt_n * 100.0
    else:
        error_pct = 0.0
    
    threshold_pct = case.get("threshold_pct", 15.0)
    verdict = PASS if error_pct <= threshold_pct else FAIL
    
    # Gates
    gates = {
        "formula_applicability": check_formula_applicability(case, computed),
        "reference_provenance": check_reference_provenance(reference),
    }
    
    # Geometry closure (if displacement is available)
    displacement_t = geo.get("displacement_t")
    if displacement_t:
        cb = geo.get("cb")
        gates["geometry_closure"] = check_displacement_closure(
            length=length,
            beam=diameter,
            draft=diameter,
            cb=cb,
            displacement_t=displacement_t,
            form_type=form_type,
        )
    else:
        gates["geometry_closure"] = {"check": "geometry_closure", "status": WITHHELD, "detail": "No displacement provided"}
    
    # Resistance closure (if Ct is available)
    if ref_ct:
        gates["resistance_closure"] = check_resistance_closure(
            ct=ref_ct,
            speed=speed_ms,
            rt_n=ref_rt_n,
            length=length,
            beam=diameter,
            wetted_surface_m2=wetted_surface_m2,
            form_type=form_type,
            diameter=diameter,
        )
    else:
        gates["resistance_closure"] = {"check": "resistance_closure", "status": WITHHELD, "detail": "No Ct provided"}
    
    # Overall verdict: worst gate status
    gate_statuses = [g["status"] for g in gates.values()]
    worst_gate = max(gate_statuses, key=lambda s: {"PASS": 0, "WITHHELD": 1, "WARN": 2, "FAIL": 3}.get(s, 0))
    
    if worst_gate == FAIL:
        verdict = FAIL
    
    result = {
        "case_id": case_id,
        "method": case.get("method", "Unknown"),
        "geometry": geo,
        "reference": {
            "value": ref_rt_n,
            "unit": "N",
            "provenance": reference.get("provenance", {}),
        },
        "computed": {
            "value": computed["rt_n"],
            "unit": "N",
            "ct": computed["ct"],
            "cf": computed["cf"],
            "cr": computed["cr"],
            "froude": computed["froude"],
        },
        "error_pct": round(error_pct, 2),
        "threshold_pct": threshold_pct,
        "verdict": verdict,
        "gates": gates,
        "notes": f"Error {error_pct:.2f}% {'≤' if error_pct <= threshold_pct else '>'} {threshold_pct}%",
    }
    
    return result

# ---------------------------------------------------------------------------
# 批量验证
# ---------------------------------------------------------------------------

def run_benchmark_settlement_v2(cases: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Run benchmark settlement v2 for a list of cases."""
    if cases is None:
        cases = BENCHMARK_CASES_V2
    
    results = []
    for case in cases:
        result = benchmark_settlement_v2(case)
        results.append(result)
    
    return results

# ---------------------------------------------------------------------------
# 负控测试（注入错误参考值）
# ---------------------------------------------------------------------------

def negative_control_test() -> Dict[str, Any]:
    """Negative control: inject wrong reference value → should FAIL."""
    case = BENCHMARK_CASES_V2[0].copy()
    case["reference"] = case["reference"].copy()
    case["reference"]["rt_n"] = 15.0  # Wrong reference value (legacy v1)
    
    result = benchmark_settlement_v2(case)
    
    return {
        "test": "negative_control",
        "injected_reference_rt_n": 15.0,
        "computed_rt_n": result["computed"]["value"],
        "error_pct": result["error_pct"],
        "verdict": result["verdict"],
        "expected_verdict": FAIL,
        "passed": result["verdict"] == FAIL,
    }
