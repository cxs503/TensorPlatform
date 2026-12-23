"""Regression detection for cross-solver benchmark framework.

Maintains baseline results and detects regressions when solver outputs
deviate beyond configured thresholds.

Zero domain semantics: thresholds are generic, no domain-specific logic.
"""
from __future__ import annotations

import json
import hashlib
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .cases import BenchmarkCase
from .runner import SolverOutput
from .comparator import ConsistencyReport, compare_outputs
from .budget import ErrorBudget


# ---------------------------------------------------------------------------
# Baseline storage
# ---------------------------------------------------------------------------
@dataclass
class BaselineEntry:
    """Single baseline entry for a case/solver pair."""
    case_id: str
    solver_name: str
    solver_version: str
    timestamp: str
    key_quantities: Dict[str, float]
    field_digests: Dict[str, str]  # field_name -> SHA-256 digest
    total_l2_error: float  # vs reference or other solver
    consistency_report_digest: str  # digest of full consistency report

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BaselineEntry":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class BaselineStore:
    """Store of baseline results."""
    entries: List[BaselineEntry] = field(default_factory=list)

    def add(self, entry: BaselineEntry) -> None:
        self.entries.append(entry)

    def get(self, case_id: str, solver_name: str) -> Optional[BaselineEntry]:
        for e in self.entries:
            if e.case_id == case_id and e.solver_name == solver_name:
                return e
        return None

    def get_all_for_case(self, case_id: str) -> List[BaselineEntry]:
        return [e for e in self.entries if e.case_id == case_id]

    def to_dict(self) -> Dict[str, Any]:
        return {"entries": [e.to_dict() for e in self.entries]}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BaselineStore":
        store = cls()
        store.entries = [BaselineEntry.from_dict(e) for e in data.get("entries", [])]
        return store

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, path: Path) -> "BaselineStore":
        if not path.exists():
            return cls()
        with open(path) as f:
            return cls.from_dict(json.load(f))


# ---------------------------------------------------------------------------
# Regression detection
# ---------------------------------------------------------------------------
@dataclass
class RegressionAlert:
    """Alert when a regression is detected."""
    case_id: str
    solver_name: str
    quantity: str
    baseline_value: float
    current_value: float
    absolute_change: float
    relative_change: float
    threshold: float
    severity: str  # "warning", "critical", "info"
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RegressionReport:
    """Full regression detection report."""
    case_id: str
    solver_name: str
    baseline_version: str
    current_version: str
    alerts: List[RegressionAlert]
    n_alerts: int
    n_critical: int
    n_warning: int
    overall_status: str  # "pass", "warning", "fail"
    summary: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def detect_regression(
    baseline: BaselineEntry,
    current_output: SolverOutput,
    thresholds: Optional[Dict[str, float]] = None,
) -> RegressionReport:
    """Detect regressions by comparing current output to baseline.

    Args:
        baseline: Baseline entry to compare against
        current_output: Current solver output
        thresholds: Per-quantity thresholds (default: 5% for warning, 10% for critical)

    Returns:
        RegressionReport with alerts
    """
    if thresholds is None:
        thresholds = {
            "default_warning": 0.05,  # 5%
            "default_critical": 0.10,  # 10%
        }

    alerts = []
    common_quantities = set(baseline.key_quantities.keys()) & set(current_output.key_quantities.keys())

    for quantity in common_quantities:
        baseline_val = baseline.key_quantities[quantity]
        current_val = current_output.key_quantities[quantity]

        if abs(baseline_val) < 1e-30:
            # Reference is zero; check absolute difference
            abs_change = abs(current_val)
            if abs_change > 1e-10:
                alerts.append(RegressionAlert(
                    case_id=baseline.case_id,
                    solver_name=baseline.solver_name,
                    quantity=quantity,
                    baseline_value=baseline_val,
                    current_value=current_val,
                    absolute_change=abs_change,
                    relative_change=0.0,
                    threshold=1e-10,
                    severity="warning",
                    message=f"Non-zero value {current_val:.2e} where baseline was zero",
                ))
            continue

        abs_change = abs(current_val - baseline_val)
        rel_change = abs_change / abs(baseline_val)

        # Determine severity
        warning_thresh = thresholds.get(f"{quantity}_warning", thresholds.get("default_warning", 0.05))
        critical_thresh = thresholds.get(f"{quantity}_critical", thresholds.get("default_critical", 0.10))

        if rel_change >= critical_thresh:
            severity = "critical"
        elif rel_change >= warning_thresh:
            severity = "warning"
        else:
            continue  # No alert

        alerts.append(RegressionAlert(
            case_id=baseline.case_id,
            solver_name=baseline.solver_name,
            quantity=quantity,
            baseline_value=baseline_val,
            current_value=current_val,
            absolute_change=abs_change,
            relative_change=rel_change,
            threshold=critical_thresh if severity == "critical" else warning_thresh,
            severity=severity,
            message=f"{quantity}: {rel_change*100:.1f}% change (threshold: {critical_thresh*100 if severity == 'critical' else warning_thresh*100:.1f}%)",
        ))

    # Determine overall status
    n_critical = sum(1 for a in alerts if a.severity == "critical")
    n_warning = sum(1 for a in alerts if a.severity == "warning")

    if n_critical > 0:
        overall_status = "fail"
    elif n_warning > 0:
        overall_status = "warning"
    else:
        overall_status = "pass"

    summary = {
        "n_quantities_compared": len(common_quantities),
        "n_alerts": len(alerts),
        "n_critical": n_critical,
        "n_warning": n_warning,
        "overall_status": overall_status,
    }

    return RegressionReport(
        case_id=baseline.case_id,
        solver_name=baseline.solver_name,
        baseline_version=baseline.solver_version,
        current_version=current_output.solver_version,
        alerts=alerts,
        n_alerts=len(alerts),
        n_critical=n_critical,
        n_warning=n_warning,
        overall_status=overall_status,
        summary=summary,
    )


def check_all_against_baseline(
    baseline_store: BaselineStore,
    current_outputs: List[SolverOutput],
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, RegressionReport]:
    """Check all current outputs against their baselines."""
    reports = {}
    for output in current_outputs:
        baseline = baseline_store.get(output.case_id, output.solver_name)
        if baseline is not None:
            report = detect_regression(baseline, output, thresholds)
            reports[f"{output.case_id}/{output.solver_name}"] = report
    return reports


# ---------------------------------------------------------------------------
# Baseline management
# ---------------------------------------------------------------------------
def create_baseline(
    case: BenchmarkCase,
    output: SolverOutput,
    consistency_report: Optional[ConsistencyReport] = None,
) -> BaselineEntry:
    """Create a baseline entry from a solver output."""
    # Compute field digests
    field_digests = {}
    for name, arr in output.fields.items():
        field_digests[name] = hashlib.sha256(arr.tobytes()).hexdigest()

    # Compute consistency report digest
    cons_digest = ""
    if consistency_report is not None:
        cons_digest = hashlib.sha256(
            json.dumps(consistency_report.to_dict(), sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    return BaselineEntry(
        case_id=case.case_id,
        solver_name=output.solver_name,
        solver_version=output.solver_version,
        timestamp=output.metadata.get("timestamp", ""),
        key_quantities=output.key_quantities,
        field_digests=field_digests,
        total_l2_error=consistency_report.overall_l2_error if consistency_report else 0.0,
        consistency_report_digest=cons_digest,
    )


def inject_regression(
    baseline_store: BaselineStore,
    case_id: str,
    solver_name: str,
    perturbation_pct: float = 0.15,  # 15% perturbation
    seed: int = 42,
) -> SolverOutput:
    """Inject a regression into a solver output for testing.

    Creates a perturbed output by modifying key quantities.
    """
    baseline = baseline_store.get(case_id, solver_name)
    if baseline is None:
        raise ValueError(f"No baseline found for {case_id}/{solver_name}")

    rng = np.random.default_rng(seed)
    perturbed_quantities = {}

    for qname, qval in baseline.key_quantities.items():
        if abs(qval) > 1e-30:
            # Perturb by random amount up to perturbation_pct
            factor = 1.0 + rng.uniform(-perturbation_pct, perturbation_pct)
            perturbed_quantities[qname] = qval * factor
        else:
            perturbed_quantities[qname] = qval

    # Create perturbed output
    perturbed = SolverOutput(
        solver_name=solver_name,
        solver_version=baseline.solver_version + "+regression",
        case_id=case_id,
        step=baseline.key_quantities.get("_step", 0),
        time=baseline.key_quantities.get("_time", 0.0),
        fields={},  # No fields for simplicity
        key_quantities=perturbed_quantities,
        conservation_residuals={},
        metadata={"perturbed": True, "perturbation_pct": perturbation_pct},
    )

    return perturbed
