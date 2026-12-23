"""Cross-solver benchmark API endpoints.

Provides HTTP interface for:
- Listing benchmark cases
- Running cases on solvers
- Comparing solver outputs
- Computing error budgets
- Regression detection

Zero domain semantics: all endpoints use generic case/solver names.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.deps import require_auth
from api.domain.tensor_common import resolved_org
from api.tenant_access import is_admin
from database.config import get_db

from tools.cross_solver_benchmark import (
    BenchmarkCase,
    SolverOutput,
    ConsistencyReport,
    ErrorBudget,
    RegressionReport,
    BaselineStore,
    get_case,
    list_cases,
    run_case_on_solver,
    run_case_on_all_solvers,
    compare_outputs,
    compare_all_pairs,
    compute_error_budget,
    compute_error_budgets_for_case,
    detect_regression,
    check_all_against_baseline,
    create_baseline,
    inject_regression,
)

router = APIRouter(prefix="/tensor/cross-solver-benchmark", tags=["cross-solver-benchmark"])

# Baseline store (in-memory for now; could be persisted to DB)
_baseline_store: BaselineStore = BaselineStore()


# ---------------------------------------------------------------------------
# Request/Response models
# ---------------------------------------------------------------------------
class RunCaseRequest(BaseModel):
    case_id: str
    solver_name: str
    params: Dict[str, Any] = Field(default_factory=dict)


class RunAllSolversRequest(BaseModel):
    case_id: str
    params: Dict[str, Any] = Field(default_factory=dict)


class CompareRequest(BaseModel):
    case_id: str
    solver_names: List[str]


class ErrorBudgetRequest(BaseModel):
    case_id: str
    solver_names: List[str]
    reference_value: Optional[float] = None


class RegressionCheckRequest(BaseModel):
    case_id: str
    solver_name: str
    thresholds: Dict[str, float] = Field(default_factory=dict)


class BaselineUpdateRequest(BaseModel):
    case_id: str
    solver_name: str
    output: Dict[str, Any]


class BenchmarkResult(BaseModel):
    case_id: str
    solver_name: str
    solver_version: str
    step: int
    time: float
    key_quantities: Dict[str, float]
    conservation_residuals: Dict[str, float]
    digest: str


class ConsistencyResult(BaseModel):
    case_id: str
    solver_a: str
    solver_b: str
    field_comparisons: List[Dict[str, Any]]
    quantity_comparisons: List[Dict[str, Any]]
    conservation_comparisons: List[Dict[str, Any]]
    overall_l2_error: float
    overall_linf_error: float
    overall_relative_error: float
    consensus: str
    summary: Dict[str, Any]


class ErrorBudgetResult(BaseModel):
    case_id: str
    solver_a: str
    solver_b: str
    quantity: str
    total_error: float
    components: List[Dict[str, Any]]
    residuals_sum: float
    balance: float
    summary: Dict[str, Any]


class RegressionResult(BaseModel):
    case_id: str
    solver_name: str
    baseline_version: str
    current_version: str
    alerts: List[Dict[str, Any]]
    n_alerts: int
    n_critical: int
    n_warning: int
    overall_status: str
    summary: Dict[str, Any]


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------
@router.get("/cases", dependencies=[Depends(require_auth)])
def list_benchmark_cases():
    """List all available benchmark cases."""
    case_ids = list_cases()
    cases = []
    for cid in case_ids:
        case = get_case(cid)
        if case is not None:
            cases.append(case.to_dict())
    return {"cases": cases, "total": len(cases)}


@router.get("/cases/{case_id}", dependencies=[Depends(require_auth)])
def get_benchmark_case(case_id: str):
    """Get a specific benchmark case definition."""
    case = get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {case_id}")
    return case.to_dict()


@router.post("/run", dependencies=[Depends(require_auth)])
def run_case(body: RunCaseRequest, db: Session = Depends(get_db),
             user: dict = Depends(require_auth)):
    """Run a benchmark case on a specific solver."""
    case = get_case(body.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {body.case_id}")

    try:
        output = run_case_on_solver(body.case_id, body.solver_name, body.params)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return BenchmarkResult(
        case_id=output.case_id,
        solver_name=output.solver_name,
        solver_version=output.solver_version,
        step=output.step,
        time=output.time,
        key_quantities=output.key_quantities,
        conservation_residuals=output.conservation_residuals,
        digest=output.digest(),
    )


@router.post("/run-all", dependencies=[Depends(require_auth)])
def run_case_all_solvers(body: RunAllSolversRequest, db: Session = Depends(get_db),
                         user: dict = Depends(require_auth)):
    """Run a benchmark case on all available solvers."""
    case = get_case(body.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {body.case_id}")

    outputs = run_case_on_all_solvers(body.case_id, body.params)
    results = []
    for output in outputs:
        results.append(BenchmarkResult(
            case_id=output.case_id,
            solver_name=output.solver_name,
            solver_version=output.solver_version,
            step=output.step,
            time=output.time,
            key_quantities=output.key_quantities,
            conservation_residuals=output.conservation_residuals,
            digest=output.digest(),
        ))

    return {"case_id": body.case_id, "results": [r.dict() for r in results]}


@router.post("/compare", dependencies=[Depends(require_auth)])
def compare_solvers(body: CompareRequest, db: Session = Depends(get_db),
                    user: dict = Depends(require_auth)):
    """Compare solver outputs for a case."""
    case = get_case(body.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {body.case_id}")

    # Run all specified solvers
    outputs = []
    for solver_name in body.solver_names:
        try:
            output = run_case_on_solver(body.case_id, solver_name)
            outputs.append(output)
        except ValueError:
            continue

    if len(outputs) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 solver outputs for comparison")

    reports = compare_all_pairs(outputs)
    results = []
    for report in reports:
        results.append(ConsistencyResult(
            case_id=report.case_id,
            solver_a=report.solver_a,
            solver_b=report.solver_b,
            field_comparisons=[fc.to_dict() for fc in report.field_comparisons],
            quantity_comparisons=[qc.to_dict() for qc in report.quantity_comparisons],
            conservation_comparisons=[cc.to_dict() for cc in report.conservation_comparisons],
            overall_l2_error=report.overall_l2_error,
            overall_linf_error=report.overall_linf_error,
            overall_relative_error=report.overall_relative_error,
            consensus=report.consensus,
            summary=report.summary,
        ))

    return {"case_id": body.case_id, "reports": [r.dict() for r in results]}


@router.post("/error-budget", dependencies=[Depends(require_auth)])
def compute_error_budget_endpoint(body: ErrorBudgetRequest, db: Session = Depends(get_db),
                                  user: dict = Depends(require_auth)):
    """Compute error budget for a case."""
    case = get_case(body.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {body.case_id}")

    # Run all specified solvers
    outputs = []
    for solver_name in body.solver_names:
        try:
            output = run_case_on_solver(body.case_id, solver_name)
            outputs.append(output)
        except ValueError:
            continue

    if len(outputs) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 solver outputs for error budget")

    budgets = compute_error_budgets_for_case(case, outputs, body.reference_value)
    results = []
    for budget in budgets:
        results.append(ErrorBudgetResult(
            case_id=budget.case_id,
            solver_a=budget.solver_a,
            solver_b=budget.solver_b,
            quantity=budget.quantity,
            total_error=budget.total_error,
            components=[c.to_dict() for c in budget.components],
            residuals_sum=budget.residuals_sum,
            balance=budget.balance,
            summary=budget.summary,
        ))

    return {"case_id": body.case_id, "budgets": [r.dict() for r in results]}


@router.post("/regression-check", dependencies=[Depends(require_auth)])
def check_regression(body: RegressionCheckRequest, db: Session = Depends(get_db),
                     user: dict = Depends(require_auth)):
    """Check for regressions against baseline."""
    case = get_case(body.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {body.case_id}")

    baseline = _baseline_store.get(body.case_id, body.solver_name)
    if baseline is None:
        raise HTTPException(status_code=404, detail=f"No baseline found for {body.case_id}/{body.solver_name}")

    # Run current solver
    try:
        current_output = run_case_on_solver(body.case_id, body.solver_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    report = detect_regression(baseline, current_output, body.thresholds)
    return RegressionResult(
        case_id=report.case_id,
        solver_name=report.solver_name,
        baseline_version=report.baseline_version,
        current_version=report.current_version,
        alerts=[a.to_dict() for a in report.alerts],
        n_alerts=report.n_alerts,
        n_critical=report.n_critical,
        n_warning=report.n_warning,
        overall_status=report.overall_status,
        summary=report.summary,
    )


@router.post("/baseline/update", dependencies=[Depends(require_auth)])
def update_baseline(body: BaselineUpdateRequest, db: Session = Depends(get_db),
                    user: dict = Depends(require_auth)):
    """Update baseline for a case/solver pair."""
    case = get_case(body.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {body.case_id}")

    output = SolverOutput.from_dict(body.output)
    baseline = create_baseline(case, output)
    _baseline_store.add(baseline)

    return {"status": "ok", "case_id": body.case_id, "solver_name": body.solver_name}


@router.post("/regression/inject", dependencies=[Depends(require_auth)])
def inject_regression_endpoint(body: RegressionCheckRequest, db: Session = Depends(get_db),
                               user: dict = Depends(require_auth)):
    """Inject a regression for testing purposes."""
    case = get_case(body.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case not found: {body.case_id}")

    baseline = _baseline_store.get(body.case_id, body.solver_name)
    if baseline is None:
        raise HTTPException(status_code=404, detail=f"No baseline found for {body.case_id}/{body.solver_name}")

    perturbed = inject_regression(_baseline_store, body.case_id, body.solver_name, perturbation_pct=0.15)
    report = detect_regression(baseline, perturbed, body.thresholds)

    return {
        "injected": True,
        "regression_report": RegressionResult(
            case_id=report.case_id,
            solver_name=report.solver_name,
            baseline_version=report.baseline_version,
            current_version=report.current_version,
            alerts=[a.to_dict() for a in report.alerts],
            n_alerts=report.n_alerts,
            n_critical=report.n_critical,
            n_warning=report.n_warning,
            overall_status=report.overall_status,
            summary=report.summary,
        ).dict(),
    }


@router.get("/baseline/list", dependencies=[Depends(require_auth)])
def list_baselines(db: Session = Depends(get_db), user: dict = Depends(require_auth)):
    """List all stored baselines."""
    return {"baselines": [e.to_dict() for e in _baseline_store.entries]}
