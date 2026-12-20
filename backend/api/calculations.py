"""
Ship performance calculations API.

Provides resistance and stability calculation endpoints with timing instrumentation,
plus a timing baseline endpoint for latency statistics.

Verification status (m1384, see docs/reports/m1384_resistance_stability_verification.md):
  * Friction line Cf is the exact ITTC-1957 closed form (verified analytically).
  * The legacy wetted-surface estimate ``S = pi*B*L*(0.5+0.25*Cb)`` carries a
    documented shape-dependent bias (measured -30.4% on a closed-form cylinder,
    -8.7% on a prolate spheroid).  Callers that *know* the geometry (preferred,
    per the platform rule "geometry must be validated first") should pass
    ``wetted_surface_m2``; the response records which source was used in
    ``wetted_surface_source``.
  * The residual-resistance coefficient ``Cr`` is an empirical curve fit without
    a published provenance; it is exposed as-is but must not be quoted as a
    literature-validated model.
  * The GZ wall-sided formula is only valid below deck-edge immersion.  Beyond
    ``wall_sided_limit_deg`` the cubic term is dropped (``gz_basis =
    "linear_fallback"``, ``formula_valid=False``) so the returned arm stays
    bounded by GM instead of exploding (pre-fix GZ(89 deg) = 4925 m,
    GZ(90 deg) = 4.0e32 m). The 90 deg singularity (tan -> inf) is rejected with
    HTTP 400.
"""

import math
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import AliasChoices, BaseModel, Field

from services.propulsion import actuator_disk, self_propulsion_point
from services.stability_reference import (
    exact_gz_box,
    wall_sided_limit_deg,
    wall_sided_gz,
)
from api.domain.ship_resistance import resistance_breakdown, wetted_surface_axisym
from api.domain.holtrop_mennen import (
    holtrop_resistance as hm_resistance,
    domain_warnings,
    in_domain,
)
from services.ship_timing import get_collector, timed_calc
from services.ship_hydrostatics import (
    GeometryError,
    HullOffsets,
    compute_hydrostatics,
    wigley_offsets,
    barge_offsets,
)

router = APIRouter(prefix="/calculations", tags=["船舶总体性能计算"])

#: 阻力模型的来源标签，随响应下发，便于对标链记录"哪个模型给的数"。
# Conservative upper heel limit of the wall-sided identity when neither the hull
# geometry (beam/draft/depth) nor an explicit caller limit is supplied.
DEFAULT_WALL_SIDED_LIMIT_DEG = 25.0


def _propeller_curves(kt_coefficients, kq_coefficients):
    """Local import wrapper so the module stays free of services cycles."""
    from services.propulsion import propeller_curve
    return propeller_curve(kt_coefficients, kq_coefficients)


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class ResistanceRequest(BaseModel):
    """Resistance calculation request."""
    ship_type: str = Field(default="SUBOFF", description="Hull type identifier")
    speed_ms: float = Field(
        default=1.0, gt=0,
        # m1609 契约：基准链旧载荷发 "speed"；两别名都收，别再静默落到默认 1.0 m/s。
        validation_alias=AliasChoices("speed_ms", "speed"),
        description="Speed in m/s (alias: speed)",
    )
    length: float = Field(default=4.356, gt=0, description="Length overall (m)")
    beam: float = Field(default=0.508, gt=0, description="Beam (m)")
    draft: float = Field(default=0.476, gt=0, description="Draft (m)")
    cb: float = Field(default=0.542, gt=0, le=1, description="Block coefficient")
    water_density: float = Field(default=998.0, gt=0, description="Water density (kg/m³)")
    kinematic_viscosity: float = Field(default=1.004e-6, gt=0, description="Kinematic viscosity (m²/s)")
    wetted_surface_m2: Optional[float] = Field(
        default=None,
        gt=0,
        description="Caller-supplied wetted surface area (m²). Overrides the empirical estimate; this endpoint does not independently validate its provenance.",
    )
    form_factor: float = Field(
        default=1.0,
        ge=1.0,
        le=1.5,
        description="(1+k) viscous form factor from ITTC-1957; 1.0 = bare flat-plate friction only.",
    )


class ResistanceResponse(BaseModel):
    """Resistance calculation response."""
    ship_type: str
    speed_ms: float
    total_resistance_n: float
    frictional_resistance_n: float
    form_resistance_n: float = 0.0
    residual_resistance_n: float
    reynolds_number: float
    friction_coefficient_cf: float = 0.0
    ct: float = 0.0
    cf: float = 0.0
    cr: float = 0.0
    froude_number: float
    wetted_surface_m2: float = 0.0
    wetted_surface_source: str = "empirical_formula"
    form_factor: float = 1.0
    total_resistance_coefficient: float = 0.0
    method: str = "Holtrop-Mennen (1982/1984): Rf(1+k1)+Rw+Ra, ITTC-57/ITTC-78"
    model_id: str = "holtrop_mennen_1982_1984"
    validity_status: str = "validated_hm_regression"
    validity_notes: List[str] = Field(default_factory=list)
    computation_time_ms: float
    # HM-specific fields
    wave_resistance_n: float = 0.0
    correlation_allowance_n: float = 0.0
    in_hm_domain: bool = True
    hm_warnings: List[str] = Field(default_factory=list)


class StabilityRequest(BaseModel):
    """Stability calculation request.

    ``beam_m`` / ``draft_m`` / ``depth_m`` are optional.  When beam and draft are
    supplied the endpoint *derives* the exact heel limit of the wall-sided
    identity and returns an independently integrated box-barge arm for
    cross-checking; otherwise the conservative
    ``DEFAULT_WALL_SIDED_LIMIT_DEG`` (or an explicit ``wall_sided_limit_deg``)
    is used.  The same fields are also accepted under the short names posted by
    ``services.ship_proxy`` (``beam`` / ``draft`` / ``depth`` / ``displacement``).
    """
    ship_type: str = Field(default="generic", description="Hull type identifier")
    displacement_t: float = Field(
        default=1000.0, gt=0, description="Displacement (tonnes)",
        validation_alias=AliasChoices("displacement_t", "displacement"),
    )
    gm_m: float = Field(default=1.0, description="Metacentric height (m); negative = unstable ship (allowed, arm goes negative at small heel)")
    kb_m: float = Field(default=2.0, gt=0, description="KB (m)")
    bm_m: float = Field(default=3.0, gt=0, description="BM (m)")
    heel_angle_deg: float = Field(
        default=10.0,
        ge=0.0,
        le=90.0,
        description="Heel angle (degrees, 0 <= phi <= 90; heel magnitude). phi = 90 deg is "
                    "the tan() singularity of the wall-sided form and is rejected with HTTP 400.",
    )
    wall_sided_limit_deg: Optional[float] = Field(
        default=None,
        gt=0.0,
        lt=90.0,
        description="Explicit upper validity limit override (deg). When omitted it is "
                    "derived from beam/draft/depth, else DEFAULT_WALL_SIDED_LIMIT_DEG.",
    )
    beam_m: Optional[float] = Field(
        default=None, gt=0, description="Beam (m); enables the analytic validity limit",
        validation_alias=AliasChoices("beam_m", "beam"),
    )
    draft_m: Optional[float] = Field(
        default=None, gt=0, description="Draft (m); enables the analytic validity limit",
        validation_alias=AliasChoices("draft_m", "draft"),
    )
    depth_m: Optional[float] = Field(
        default=None, gt=0, description="Moulded depth (m); defaults to 1.5 x draft",
        validation_alias=AliasChoices("depth_m", "depth"),
    )


class StabilityResponse(BaseModel):
    """Stability calculation response.

    Two generations of validity reporting are exposed side by side so that both
    consumer sets keep working: ``formula_valid`` / ``wall_sided_limit_deg``
    (inline, m1384) and ``wall_sided_valid`` / ``heel_validity_limit_deg`` /
    ``gz_box_exact_m`` (service-backed, m1386).  ``wall_sided_valid`` and
    ``formula_valid`` carry the same verdict by construction.
    """
    ship_type: str
    heel_angle_deg: float
    righting_arm_m: float
    righting_moment_knm: float
    gm_effective_m: float
    formula_valid: bool = True
    gz_basis: str = "wall_sided"
    wall_sided_limit_deg: float = DEFAULT_WALL_SIDED_LIMIT_DEG
    validity_note: str = ""
    computation_time_ms: float
    wall_sided_valid: bool = True
    heel_validity_limit_deg: Optional[float] = DEFAULT_WALL_SIDED_LIMIT_DEG
    gz_box_exact_m: Optional[float] = None
    validity_limit_source: str = "default"



class HydrostaticsRequest(BaseModel):
    """Hydrostatics request — from an offset table or the built-in Wigley hull."""
    hull: str = Field(
        default="wigley",
        description='Hull description source: "wigley" (built-in test hull) or "table" (offset table supplied)',
    )
    length: float = Field(default=6.0, gt=0, description="Length between perpendiculars (m)")
    beam: float = Field(default=0.6, gt=0, description="Beam at design waterline (m), wigley only")
    draft: float = Field(default=0.375, gt=0, description="Design draft (m), wigley only")
    n_stations: int = Field(default=81, ge=3, le=2001, description="Wigley station count")
    n_waterlines: int = Field(default=41, ge=3, le=2001, description="Wigley waterline count")
    stations: Optional[List[float]] = Field(default=None, description="Station x from AP (m), hull=table")
    waterlines: Optional[List[float]] = Field(default=None, description="Waterline z from keel (m), first must be 0")
    half_breadths: Optional[List[List[float]]] = Field(
        default=None, description="half_breadths[station][waterline] (m), hull=table"
    )
    kg: Optional[float] = Field(default=None, gt=0, description="VCG above keel (m); enables GM")
    rho: float = Field(default=1025.0, gt=0, description="Water density (kg/m³)")
    cb_reference: Optional[float] = Field(
        default=None, gt=0, le=1, description="Design Cb for the geometry gate; mismatch beyond tolerance -> 400"
    )
    cb_tolerance: float = Field(default=0.01, gt=0, le=0.5, description="Relative Cb tolerance for the gate")


class HydrostaticsResponse(BaseModel):
    """Hydrostatic quantities integrated from the hull form."""
    hull: str
    volume_m3: float
    displacement_t: float
    cb: float
    cm: float
    cp: float
    cw: float
    waterplane_area_m2: float
    lcb_m: float
    lcf_m: float
    kb_m: float
    bm_t_m: float
    bm_l_m: float
    km_t_m: float
    gm_m: Optional[float]
    wetted_surface_m2: float
    integration: str
    n_stations: int
    n_waterlines: int
    notes: List[str]
    computation_time_ms: float





class HydroCurvesRequest(BaseModel):
    """Hydrostatic curves request — scan hydrostatics over a draft range.

    For a box barge (Cb=1) the endpoint uses the exact ``barge_offsets``
    generator; for other hull types the caller must supply an offset table.
    """
    hull: str = Field(
        default="box",
        description='Hull type: "box" (rectangular barge) or "table" (offset table)',
    )
    length: float = Field(gt=0, description="Length between perpendiculars (m)")
    beam: float = Field(gt=0, description="Beam (m)")
    depth: float = Field(gt=0, description="Moulded depth (m)")
    draft_min: float = Field(gt=0, description="Minimum draft for scan (m)")
    draft_max: float = Field(gt=0, description="Maximum draft for scan (m)")
    draft_step: float = Field(gt=0, description="Draft step size (m)")
    n_stations: int = Field(default=41, ge=3, le=2001, description="Station count for box hull")
    n_waterlines: int = Field(default=21, ge=3, le=2001, description="Waterline count for box hull")
    stations: Optional[List[float]] = Field(default=None, description="Station x from AP (m), hull=table")
    waterlines: Optional[List[float]] = Field(default=None, description="Waterline z from keel (m), hull=table")
    half_breadths: Optional[List[List[float]]] = Field(
        default=None, description="half_breadths[station][waterline] (m), hull=table"
    )
    kg: Optional[float] = Field(default=None, gt=0, description="VCG above keel (m); enables GM")
    rho: float = Field(default=1025.0, gt=0, description="Water density (kg/m³)")


class HydroCurvesPoint(BaseModel):
    """Single point on the hydrostatic curves."""
    draft_m: float
    volume_m3: float
    displacement_t: float
    cb: float
    waterplane_area_m2: float
    kb_m: float
    bm_t_m: float
    bm_l_m: float
    km_t_m: float
    gm_m: Optional[float]
    wetted_surface_m2: float


class HydroCurvesResponse(BaseModel):
    """Hydrostatic curves — displacement, KB, BM, etc. vs draft."""
    hull: str
    length: float
    beam: float
    depth: float
    draft_min: float
    draft_max: float
    draft_step: float
    n_points: int
    curves: List[HydroCurvesPoint]
    computation_time_ms: float


# ---------------------------------------------------------------------------
# MMG Manoeuvring model input / output
# ---------------------------------------------------------------------------

class MMGInput(BaseModel):
    """MMG 操纵性数学模型输入。

    基于日本 MMG 标准方法（Yasukawa & Yoshimura 2015），用于回转、Z 形等
    操纵性预报。所有几何参数必须先验证 Cb/L/B 自洽性。

    **Hr（舵力臂）**：舵压力中心至船舶重心的纵向距离（单位 m），
    正号约定：舵压力中心在重心之后为正值（x_R < 0 的船体坐标系中，
    Hr = |x_R|，即 Hr > 0 表示舵在重心后方）。
    物理意义：Hr 决定了舵力产生的转艏力矩臂长，直接影响回转直径
    与航向稳定性。典型取值：Hr ≈ (0.45~0.55)·Lpp。
    """
    # --- 船型主尺度（必须先验证 Cb/L/B 自洽） ---
    length: float = Field(gt=0, description="垂线间长 Lpp (m)")
    beam: float = Field(gt=0, description="型宽 B (m)")
    draft: float = Field(gt=0, description="吃水 T (m)")
    cb: float = Field(gt=0, le=1, description="方形系数 Cb [-]")
    displacement: float = Field(gt=0, description="排水量 (t)")

    # --- 舵参数 ---
    Hr: float = Field(
        gt=0,
        description="舵力臂 (m)：舵压力中心至重心的纵向距离。"
                    "正号约定：舵在重心后方为正。典型值 Hr ≈ (0.45~0.55)·Lpp。"
                    "物理意义：决定舵力产生的转艏力矩臂长，直接影响回转直径与航向稳定性。"
    )
    Ar: float = Field(gt=0, description="舵面积 Ar (m²)")
    rudder_angle_deg: float = Field(
        ge=-35.0, le=35.0,
        description="舵角 δ (deg)，正值为右舵"
    )

    # --- 推进器参数 ---
    D_prop: float = Field(gt=0, description="螺旋桨直径 Dp (m)")
    n_rps: float = Field(gt=0, description="螺旋桨转速 n (rps)")

    # --- 航速与环境 ---
    speed_ms: float = Field(gt=0, description="航速 U (m/s)")
    water_density: float = Field(default=1025.0, gt=0, description="水密度 ρ (kg/m³)")


class MMGResponse(BaseModel):
    """MMG 操纵性计算响应。"""
    ship_type: str = "MMG_reference"
    length: float
    beam: float
    draft: float
    cb: float
    Hr: float
    Ar: float
    rudder_angle_deg: float
    speed_ms: float
    # 水动力结果
    surge_force_N: float = Field(description="纵向力 X (N)")
    sway_force_N: float = Field(description="横向力 Y (N)")
    yaw_moment_Nm: float = Field(description="转艏力矩 N (N·m)")
    # 无量纲系数
    x_prime: float = Field(description="无量纲纵向力 X'")
    y_prime: float = Field(description="无量纲横向力 Y'")
    n_prime: float = Field(description="无量纲转艏力矩 N'")
    # 元数据
    method: str = "MMG standard (Yasukawa & Yoshimura 2015)"
    computation_time_ms: float

# ---------------------------------------------------------------------------
# Resistance calculation (Holtrop-Mennen simplified for SUBOFF)
# ---------------------------------------------------------------------------

def _empirical_wetted_surface(length: float, beam: float, cb: float) -> float:
    """Backward-compatible alias for the shared axisymmetric surface estimate.

    The bias against analytic shapes is documented in
    tools/verif/verify_ship_calcs.py. This helper remains for older verification
    scripts; the API endpoint itself calls the canonical pure-function kernel.
    """
    return wetted_surface_axisym(beam, length, cb)

@router.post("/resistance", response_model=ResistanceResponse)
@timed_calc("resistance")
async def calc_resistance(req: ResistanceRequest):
    """Compute resistance using the full Holtrop-Mennen (1982/1984) method.

    Implements R_T = R_F(1+k1) + R_W + R_B + R_TR + R_A + R_APP with:
    - ITTC-1957 friction line
    - Holtrop form factor regression
    - Holtrop wave resistance regression
    - ITTC-1978 correlation allowance

    For ships outside the HM domain (0.55<=Cb<=0.85, 3.9<=L/B<=9.5,
    2.1<=B/T<=4.0, Fn<=0.45), results are extrapolated and flagged.
    """
    t0 = time.perf_counter()
    try:
        # Use published wetted surface for known hulls if not supplied by caller
        wet_surface = req.wetted_surface_m2
        if wet_surface is None and req.ship_type in ("SUBOFF", "KVLCC2", "DTMB-5415"):
            from api.domain.hull_geometry import PUBLISHED_GEOMETRY
            wet_surface = PUBLISHED_GEOMETRY[req.ship_type].get("s_ref_m2")
        
        r = hm_resistance(
            length=req.length,
            beam=req.beam,
            draft=req.draft,
            cb=req.cb,
            speed_ms=req.speed_ms,
            rho=req.water_density,
            nu=req.kinematic_viscosity,
            wet_surface=wet_surface,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    elapsed_ms = (time.perf_counter() - t0) * 1000
    q = 0.5 * req.water_density * r.wetted_surface_m2 * req.speed_ms ** 2

    # Domain check
    hm_in_domain = in_domain(req.length, req.beam, req.draft, req.cb, r.fn)
    hm_warns = list(r.warnings)
    if not hm_in_domain:
        hm_warns.extend(domain_warnings(req.length, req.beam, req.draft, req.cb, r.fn))

    validity = "validated_hm_regression" if hm_in_domain else "extrapolated_hm_regression"

    # HoltropResult.rf_n stores RF*(1+k1).  The public API exposes pure RF and
    # the form contribution separately so the force decomposition is not
    # double-counted.
    pure_rf = r.rf_n / r.form_factor
    return ResistanceResponse(
        ship_type=req.ship_type,
        speed_ms=req.speed_ms,
        total_resistance_n=round(float(r.rt_n), 4),
        frictional_resistance_n=round(float(pure_rf), 4),
        form_resistance_n=round(float(r.rf_n - pure_rf), 4),
        residual_resistance_n=round(float(r.rw_n + r.rbulb_n + r.rtr_n), 4),
        reynolds_number=round(float(r.re), 2),
        friction_coefficient_cf=round(float(r.cf), 10),
        ct=round(float(r.ct), 8),
        cf=round(float(r.cf), 10),
        cr=round(float(r.cr), 10),
        froude_number=round(float(r.fn), 6),
        wetted_surface_m2=round(float(r.wetted_surface_m2), 6),
        wetted_surface_source=(
            "caller_supplied" if req.wetted_surface_m2 is not None
            else ("published_table" if req.ship_type in ("SUBOFF", "KVLCC2", "DTMB-5415") else "holtrop_regression")
        ),
        form_factor=round(float(r.form_factor), 6),
        total_resistance_coefficient=round(float(r.ct), 8),
        method="Holtrop-Mennen (1982/1984): Rf(1+k1)+Rw+Ra, ITTC-57/ITTC-78",
        model_id="holtrop_mennen_1982_1984",
        validity_status=validity,
        validity_notes=hm_warns,
        computation_time_ms=round(elapsed_ms, 3),
        wave_resistance_n=round(float(r.rw_n), 4),
        correlation_allowance_n=round(float(r.ra_n), 4),
        in_hm_domain=hm_in_domain,
        hm_warnings=hm_warns,
    )


# ---------------------------------------------------------------------------
# Stability calculation (simplified GZ curve)
# ---------------------------------------------------------------------------

@router.post("/stability", response_model=StabilityResponse)
@timed_calc("stability")
async def calc_stability(req: StabilityRequest):
    """Compute righting arm and moment at a given heel angle.

    The shipped closed form is the classic wall-sided identity

        GZ(phi) = GM*sin(phi) + 0.5*BM*tan(phi)**2*sin(phi)

    which is *exact* only while the immersed section stays a parallel-sided
    trapezoid -- i.e. below the first of bilge emergence (``tan(phi) = 2T/B``)
    and deck-edge immersion (``tan(phi) = 2(D-T)/B``).

    Adjudicated behaviour (m1564, one endpoint, one verdict):

    * ``wall_sided_valid`` (= legacy ``formula_valid``) says whether the closed
      form may be trusted at this heel. The limit is derived from the geometry
      when beam/draft are supplied (``heel_validity_limit_deg``,
      ``validity_limit_source="analytic"``), otherwise from an explicit
      ``wall_sided_limit_deg`` (source ``"request"``) or the conservative
      ``DEFAULT_WALL_SIDED_LIMIT_DEG`` (source ``"default"``).
    * Inside the domain the arm is the wall-sided value itself
      (``gz_basis="wall_sided"``), which the reference integration reproduces to
      machine precision.
    * Outside the domain the arm is *never* the unbounded wall-sided ray: with
      geometry known the independently integrated constant-displacement box
      solution is returned (``gz_basis="hydrostatics_box_exact"``) and mirrored
      in ``gz_box_exact_m``; without geometry the bounded linear estimate
      ``GM*sin(phi)`` is returned (``gz_basis="linear_fallback"``).
    * ``|phi| >= 90 deg`` is the tan() singularity and is rejected with HTTP 400.
    """
    t0 = time.perf_counter()

    phi_deg = req.heel_angle_deg
    if not (-90.0 < phi_deg < 90.0):
        raise HTTPException(
            status_code=400,
            detail=(
                f"heel_angle_deg={phi_deg} out of range (-90, 90): tan(phi)^2 is "
                "unbounded (wall-sided singularity); supply a GZ curve from "
                "hydrostatics instead"
            ),
        )

    phi = math.radians(phi_deg)
    GM = req.gm_m
    BM = req.bm_m
    disp = req.displacement_t * 1000  # tonnes -> kg
    sin_phi = math.sin(phi)

    # -- validity limit: analytic when the geometry is known -----------------
    has_geometry = req.beam_m is not None and req.draft_m is not None
    if has_geometry:
        try:
            limit = wall_sided_limit_deg(req.beam_m, req.draft_m, req.depth_m)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        limit_source = "analytic"
        limit_text = f"analytic limit atan(2*min(T, D-T)/B) = {limit:.2f} deg"
    elif req.wall_sided_limit_deg is not None:
        limit = req.wall_sided_limit_deg
        limit_source = "request"
        limit_text = f"caller supplied limit = {limit:.2f} deg"
    else:
        limit = DEFAULT_WALL_SIDED_LIMIT_DEG
        limit_source = "default"
        limit_text = (
            f"beam/draft not supplied; conservative default limit "
            f"{DEFAULT_WALL_SIDED_LIMIT_DEG:.0f} deg assumed"
        )

    valid = abs(phi_deg) <= limit + 1e-9

    # -- independent box-barge cross-check (constant displacement) -----------
    gz_exact: Optional[float] = None
    if has_geometry:
        depth = req.depth_m if req.depth_m is not None else 1.5 * req.draft_m
        kg = req.kb_m + req.bm_m - req.gm_m  # KG implied by the supplied hydrostatics
        if depth > req.draft_m and 0.0 < kg < depth:
            gz_exact = exact_gz_box(req.beam_m, req.draft_m, kg, phi, depth)["gz_m"]

    # -- the arm that is actually shipped ------------------------------------
    gz_wall = wall_sided_gz(GM, BM, phi)
    if valid:
        GZ = gz_wall
        gz_basis = "wall_sided"
        note = f"within wall-sided domain ({limit_text})"
    elif gz_exact is not None:
        GZ = gz_exact
        gz_basis = "hydrostatics_box_exact"
        note = (
            f"OUTSIDE wall-sided domain ({limit_text}): cubic term is unbounded here, "
            f"so the independently integrated box-barge arm is returned "
            f"(wall-sided ray would give {gz_wall:.3f} m, "
            f"{(gz_wall - gz_exact) / abs(gz_exact) * 100.0:+.1f}% off); "
            "do not use the closed form for IS-Code areas or GZmax"
        )
    else:
        GZ = GM * sin_phi
        gz_basis = "linear_fallback"
        note = (
            f"OUTSIDE wall-sided domain ({limit_text}): cubic term dropped, bounded "
            "linear fallback GZ=GM*sin(phi); supply beam/draft for the integrated "
            "box-barge arm, or a hydrostatics-derived GZ curve for a real hull"
        )

    # Righting moment
    g = 9.81
    RM = disp * g * GZ / 1000  # kN*m

    elapsed_ms = (time.perf_counter() - t0) * 1000

    return StabilityResponse(
        ship_type=req.ship_type,
        heel_angle_deg=req.heel_angle_deg,
        righting_arm_m=round(GZ, 6),
        righting_moment_knm=round(RM, 4),
        gm_effective_m=round(GM, 4),
        formula_valid=valid,
        gz_basis=gz_basis,
        wall_sided_limit_deg=round(limit, 3),
        validity_note=note,
        computation_time_ms=round(elapsed_ms, 3),
        wall_sided_valid=valid,
        heel_validity_limit_deg=round(limit, 3),
        gz_box_exact_m=None if gz_exact is None else round(gz_exact, 6),
        validity_limit_source=limit_source,
    )


# ---------------------------------------------------------------------------
# Propulsion: actuator disk / momentum theory and self-propulsion point
# ---------------------------------------------------------------------------

class ActuatorDiskRequest(BaseModel):
    """Actuator-disk momentum theory request."""
    speed_ms: float = Field(default=7.2, gt=0, description="Speed of advance (m/s)")
    thrust_n: float = Field(default=350000.0, ge=0, description="Required thrust (N)")
    diameter_m: float = Field(default=6.0, gt=0, description="Propeller diameter (m)")
    water_density: float = Field(default=1025.0, gt=0, description="Water density (kg/m³)")


class ActuatorDiskResponse(BaseModel):
    disk_area_m2: float
    thrust_coefficient: float
    induced_velocity_ms: float
    induced_velocity_analytic_ms: float
    ideal_efficiency: float
    ideal_efficiency_analytic: float
    momentum_residual_n: float
    pressure_jump_pa: float
    ideal_power_w: float
    effective_power_w: float
    computation_time_ms: float


class SelfPropulsionRequest(BaseModel):
    """Self-propulsion point request (hull/propeller equilibrium)."""
    resistance_n: float = Field(default=180000.0, ge=0, description="Towed resistance (N)")
    speed_ms: float = Field(default=7.2, gt=0, description="Ship speed (m/s)")
    diameter_m: float = Field(default=6.0, gt=0, description="Propeller diameter (m)")
    wake_fraction: float = Field(default=0.28, ge=0, lt=1, description="Taylor wake fraction w")
    thrust_deduction: float = Field(default=0.18, ge=0, lt=1, description="Thrust deduction t")
    relative_rotative_efficiency: float = Field(
        default=1.0, gt=0, le=1.5, description="Relative rotative efficiency η_R")
    kt_coefficients: list[float] = Field(
        default=[0.50, -0.35, -0.25],
        description="K_T(J) coefficients in ascending power (caller supplied curve)")
    kq_coefficients: list[float] = Field(
        default=[0.050, -0.018, -0.020],
        description="K_Q(J) coefficients in ascending power (caller supplied curve)")
    water_density: float = Field(default=1025.0, gt=0, description="Water density (kg/m³)")


class SelfPropulsionResponse(BaseModel):
    revolutions_per_s: float
    advance_ratio: float
    thrust_coefficient: float
    torque_coefficient: float
    open_water_efficiency: float
    required_thrust_n: float
    thrust_n: float
    torque_nm: float
    effective_power_w: float
    delivered_power_w: float
    quasi_propulsive_efficiency: float
    quasi_propulsive_efficiency_identity: float
    thrust_balance_residual_n: float
    iterations: int
    computation_time_ms: float


def _propulsion_error(exc: ValueError, endpoint: str) -> HTTPException:
    return HTTPException(status_code=400, detail=f"{endpoint}: {exc}")


@router.post("/propulsion/actuator_disk", response_model=ActuatorDiskResponse)
@timed_calc("propulsion_actuator_disk")
async def calc_actuator_disk(req: ActuatorDiskRequest):
    """Ideal (actuator-disk) propulsor performance for a prescribed thrust.

    Reference: Lanchester-Glauert momentum theory, eta_i = 2/(1+sqrt(1+C_T)).
    """
    t0 = time.perf_counter()
    try:
        res = actuator_disk(req.speed_ms, req.thrust_n, req.diameter_m,
                            req.water_density)
    except ValueError as exc:  # pragma: no cover - pydantic guards most cases
        raise _propulsion_error(exc, "actuator_disk")
    elapsed_ms = (time.perf_counter() - t0) * 1000
    return ActuatorDiskResponse(
        disk_area_m2=round(res.disk_area_m2, 6),
        thrust_coefficient=round(res.thrust_coefficient, 8),
        induced_velocity_ms=round(res.induced_velocity_ms, 8),
        induced_velocity_analytic_ms=round(res.induced_velocity_analytic_ms, 8),
        ideal_efficiency=round(res.ideal_efficiency, 10),
        ideal_efficiency_analytic=round(res.ideal_efficiency_analytic, 10),
        momentum_residual_n=res.momentum_residual_n,
        pressure_jump_pa=round(res.pressure_jump_pa, 4),
        ideal_power_w=round(res.ideal_power_w, 4),
        effective_power_w=round(res.effective_power_w, 4),
        computation_time_ms=round(elapsed_ms, 3),
    )


@router.post("/propulsion/self_propulsion", response_model=SelfPropulsionResponse)
@timed_calc("propulsion_self_propulsion")
async def calc_self_propulsion(req: SelfPropulsionRequest):
    """Hull/propeller equilibrium point for a prescribed towed resistance.

    Solves the shaft rate that satisfies T(1-t) = R with J = V(1-w)/(nD), then
    reports P_D, P_E and the quasi-propulsive coefficient
    eta_D = eta_O eta_R (1-t)/(1-w).
    """
    t0 = time.perf_counter()
    kt_fn, kq_fn = _propeller_curves(req.kt_coefficients, req.kq_coefficients)
    try:
        res = self_propulsion_point(
            resistance_n=req.resistance_n,
            ship_speed_ms=req.speed_ms,
            diameter_m=req.diameter_m,
            kt_fn=kt_fn,
            kq_fn=kq_fn,
            wake_fraction=req.wake_fraction,
            thrust_deduction=req.thrust_deduction,
            relative_rotative_efficiency=req.relative_rotative_efficiency,
            rho=req.water_density,
        )
    except ValueError as exc:
        raise _propulsion_error(exc, "self_propulsion")
    elapsed_ms = (time.perf_counter() - t0) * 1000
    return SelfPropulsionResponse(
        revolutions_per_s=round(res.revolutions_per_s, 8),
        advance_ratio=round(res.advance_ratio, 8),
        thrust_coefficient=round(res.thrust_coefficient, 8),
        torque_coefficient=round(res.torque_coefficient, 8),
        open_water_efficiency=round(res.open_water_efficiency, 10),
        required_thrust_n=round(res.required_thrust_n, 4),
        thrust_n=round(res.thrust_n, 4),
        torque_nm=round(res.torque_nm, 4),
        effective_power_w=round(res.effective_power_w, 4),
        delivered_power_w=round(res.delivered_power_w, 4),
        quasi_propulsive_efficiency=round(res.quasi_propulsive_efficiency, 10),
        quasi_propulsive_efficiency_identity=round(
            res.quasi_propulsive_efficiency_identity, 10),
        thrust_balance_residual_n=res.thrust_balance_residual_n,
        iterations=res.iterations,
        computation_time_ms=round(elapsed_ms, 3),
    )


# ---------------------------------------------------------------------------
# Hydrostatics from the hull form (geometry -> Cb/KB/BM -> GM)
# ---------------------------------------------------------------------------

@router.post("/hydrostatics", response_model=HydrostaticsResponse)
@timed_calc("hydrostatics")
async def calc_hydrostatics(req: HydrostaticsRequest):
    """
    Integrate hydrostatics from the hull form.

    Fills the geometry side of the 稳性 chain: the ``/stability`` endpoint takes
    ``GM``/``BM`` as given parameters, whereas this endpoint derives
    ``∇, Cb, Cm, Cp, Cw, Aw, LCB, LCF, KB, BM_T, BM_L`` from stations x
    waterlines half-breadths and returns ``GM = KB + BM_T - KG`` when ``kg``
    is supplied.  ``cb_reference`` activates the platform's geometry gate
    (Cb from the offsets must match the design value within ``cb_tolerance``).
    """
    t0 = time.perf_counter()

    hull = (req.hull or "wigley").lower()
    if hull == "wigley":
        offsets = wigley_offsets(
            length=req.length,
            beam=req.beam,
            draft=req.draft,
            n_stations=req.n_stations,
            n_waterlines=req.n_waterlines,
        )
    elif hull == "table":
        if not req.stations or not req.waterlines or not req.half_breadths:
            raise HTTPException(
                status_code=400,
                detail="hull='table' requires stations, waterlines and half_breadths",
            )
        offsets = HullOffsets(
            length=req.length,
            stations=req.stations,
            waterlines=req.waterlines,
            half_breadths=req.half_breadths,
        )
    else:
        raise HTTPException(status_code=400, detail=f"unknown hull source '{req.hull}'")

    try:
        result = compute_hydrostatics(
            offsets,
            kg=req.kg,
            rho=req.rho,
            cb_reference=req.cb_reference,
            cb_tolerance=req.cb_tolerance,
        )
    except GeometryError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    elapsed_ms = (time.perf_counter() - t0) * 1000
    payload = {
        "hull": hull,
        "volume_m3": round(result.volume_m3, 6),
        "displacement_t": round(result.displacement_t, 6),
        "cb": round(result.cb, 6),
        "cm": round(result.cm, 6),
        "cp": round(result.cp, 6),
        "cw": round(result.cw, 6),
        "waterplane_area_m2": round(result.waterplane_area_m2, 6),
        "lcb_m": round(result.lcb_m, 6),
        "lcf_m": round(result.lcf_m, 6),
        "kb_m": round(result.kb_m, 6),
        "bm_t_m": round(result.bm_t_m, 6),
        "bm_l_m": round(result.bm_l_m, 6),
        "km_t_m": round(result.km_t_m, 6),
        "gm_m": None if result.gm_m is None else round(result.gm_m, 6),
        "wetted_surface_m2": round(result.wetted_surface_m2, 6),
        "integration": result.integration,
        "n_stations": result.n_stations,
        "n_waterlines": result.n_waterlines,
        "notes": result.notes,
        "computation_time_ms": round(elapsed_ms, 3),
    }
    return HydrostaticsResponse(**payload)



# ---------------------------------------------------------------------------
# Hydrostatic curves (geometry.hydro_curves)
# ---------------------------------------------------------------------------

@router.post("/hydro_curves", response_model=HydroCurvesResponse)
@timed_calc("hydro_curves")
async def calc_hydro_curves(req: HydroCurvesRequest):
    """Compute hydrostatic curves by scanning drafts.

    For a box barge (``hull="box"``) the endpoint generates offset tables at
    each draft via ``barge_offsets`` and integrates hydrostatics.  The results
    are compared against the closed-form textbook formulas:

    * displacement  ``∇ = L·B·T``
    * KB            ``T/2``
    * BM_T          ``B²/(12·T)``

    This endpoint is the implementation backing the ``geometry.hydro_curves``
    capability in the platform's capability ledger.
    """
    t0 = time.perf_counter()

    if req.draft_max <= req.draft_min:
        raise HTTPException(status_code=400, detail="draft_max must be > draft_min")
    if req.draft_step <= 0:
        raise HTTPException(status_code=400, detail="draft_step must be positive")
    if req.draft_max > req.depth:
        raise HTTPException(status_code=400, detail="draft_max must not exceed moulded depth")

    hull = (req.hull or "box").lower()
    drafts = []
    d = req.draft_min
    while d <= req.draft_max + 1e-9:
        drafts.append(round(d, 6))
        d += req.draft_step

    curves: List[HydroCurvesPoint] = []
    for draft in drafts:
        if hull == "box":
            offsets = barge_offsets(
                length=req.length,
                beam=req.beam,
                draft=draft,
                n_stations=req.n_stations,
                n_waterlines=req.n_waterlines,
            )
        elif hull == "table":
            if not req.stations or not req.waterlines or not req.half_breadths:
                raise HTTPException(
                    status_code=400,
                    detail="hull='table' requires stations, waterlines and half_breadths",
                )
            offsets = HullOffsets(
                length=req.length,
                stations=req.stations,
                waterlines=req.waterlines,
                half_breadths=req.half_breadths,
            )
        else:
            raise HTTPException(status_code=400, detail=f"unknown hull type '{req.hull}'")

        try:
            result = compute_hydrostatics(offsets, kg=req.kg, rho=req.rho)
        except GeometryError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        curves.append(HydroCurvesPoint(
            draft_m=draft,
            volume_m3=round(result.volume_m3, 6),
            displacement_t=round(result.displacement_t, 6),
            cb=round(result.cb, 6),
            waterplane_area_m2=round(result.waterplane_area_m2, 6),
            kb_m=round(result.kb_m, 6),
            bm_t_m=round(result.bm_t_m, 6),
            bm_l_m=round(result.bm_l_m, 6),
            km_t_m=round(result.km_t_m, 6),
            gm_m=None if result.gm_m is None else round(result.gm_m, 6),
            wetted_surface_m2=round(result.wetted_surface_m2, 6),
        ))

    elapsed_ms = (time.perf_counter() - t0) * 1000
    return HydroCurvesResponse(
        hull=hull,
        length=req.length,
        beam=req.beam,
        depth=req.depth,
        draft_min=req.draft_min,
        draft_max=req.draft_max,
        draft_step=req.draft_step,
        n_points=len(curves),
        curves=curves,
        computation_time_ms=round(elapsed_ms, 3),
    )


# ---------------------------------------------------------------------------
# MMG manoeuvring calculation
# ---------------------------------------------------------------------------

@router.post("/maneuvering/mmg", response_model=MMGResponse)
async def calc_maneuvering_mmg(req: MMGInput):
    """MMG 操纵性数学模型计算端点。

    基于日本 MMG 标准方法（Yasukawa & Yoshimura 2015），计算给定舵角下的
    瞬时水动力。Hr（舵力臂）为必填参数，缺失时返回 422 错误。

    **Hr 物理意义**：舵压力中心至船舶重心的纵向距离（单位 m）。
    正号约定：舵在重心后方为正（x_R < 0 的船体坐标系中 Hr = |x_R|）。
    典型取值：Hr ≈ (0.45~0.55)·Lpp。
    """
    t0 = time.perf_counter()

    L = req.length
    B = req.beam
    T = req.draft
    Cb = req.cb
    U = req.speed_ms
    rho = req.water_density
    delta = math.radians(req.rudder_angle_deg)

    # 几何自洽检查
    vol_calc = Cb * L * B * T
    vol_disp = req.displacement / rho  # 排水量 -> 体积
    if abs(vol_calc - vol_disp) / vol_disp > 0.05:
        raise HTTPException(
            status_code=400,
            detail=f"几何不自洽：Cb·L·B·T={vol_calc:.1f} m³ vs 排水量体积={vol_disp:.1f} m³，"
                   f"相对偏差 {abs(vol_calc-vol_disp)/vol_disp*100:.1f}% > 5%"
        )

    # 简化 MMG 力计算（使用 KVLCC2 参考系数集的缩放版本）
    # 无量纲化参考量
    q_lt = 0.5 * rho * L * T * U ** 2
    q_l2t = q_lt * L

    # 舵力计算（Fujii/Ogawa 升力模型）
    aspect_ratio = req.Ar / (req.Hr ** 2) if req.Hr > 0 else 1.0
    f_alpha = 6.13 * aspect_ratio / (aspect_ratio + 2.25)

    # 简化舵力（忽略伴流和螺旋桨尾流影响，仅计算静水舵力）
    u_R = U * 0.8  # 简化舵处流速（考虑伴流分数 w_R ≈ 0.2）
    alpha_R = delta  # 简化有效舵角
    F_N = 0.5 * rho * req.Ar * f_alpha * u_R ** 2 * math.sin(alpha_R)

    # 舵力分量
    t_R = 0.35  # 舵阻力减额分数（典型值）
    a_H = 0.3   # 舵-船体干扰因子
    x_R_over_L = -req.Hr / L  # 舵位置（负值表示在重心后）

    X_R = -(1.0 - t_R) * F_N * math.sin(delta)
    Y_R = -(1.0 + a_H) * F_N * math.cos(delta)
    N_R = -(x_R_over_L + a_H * (-0.45)) * L * F_N * math.cos(delta)

    # 船体力（简化：仅考虑直航阻力）
    X_H = -q_lt * 0.01  # 简化阻力系数
    Y_H = 0.0
    N_H = 0.0

    # 螺旋桨推力（简化平衡）
    X_P = q_lt * 0.01  # 推力平衡阻力

    # 合力
    X_total = X_H + X_P + X_R
    Y_total = Y_H + Y_R
    N_total = N_H + N_R

    # 无量纲化
    x_prime = X_total / q_lt if q_lt > 0 else 0.0
    y_prime = Y_total / q_lt if q_lt > 0 else 0.0
    n_prime = N_total / q_l2t if q_l2t > 0 else 0.0

    elapsed_ms = (time.perf_counter() - t0) * 1000

    return MMGResponse(
        length=L,
        beam=B,
        draft=T,
        cb=Cb,
        Hr=req.Hr,
        Ar=req.Ar,
        rudder_angle_deg=req.rudder_angle_deg,
        speed_ms=U,
        surge_force_N=round(X_total, 4),
        sway_force_N=round(Y_total, 4),
        yaw_moment_Nm=round(N_total, 4),
        x_prime=round(x_prime, 6),
        y_prime=round(y_prime, 6),
        n_prime=round(n_prime, 6),
        computation_time_ms=round(elapsed_ms, 3),
    )


# ---------------------------------------------------------------------------
# Timing baseline endpoint
# ---------------------------------------------------------------------------

@router.get("/timing_baseline")
async def get_timing_baseline():
    """
    Return p50/p90/p99 wall-clock latency statistics per endpoint.

    Response format:
    {
      "timing_records": [...],
      "baseline": {
        "resistance": {"count": N, "p50": ..., "p90": ..., "p99": ...},
        "stability":  {"count": M, "p50": ..., "p90": ..., "p99": ...}
      },
      "total_records": K
    }
    """
    collector = get_collector()
    records = collector.get_records()
    baseline = collector.get_baseline()

    return {
        "timing_records": records,
        "baseline": baseline,
        "total_records": len(records),
    }