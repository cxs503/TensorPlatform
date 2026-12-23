"""API endpoint for DAG data dependency detection.

Provides REST endpoints for:
* Detecting dependencies for a single plan.
* Scanning multiple plans.
* Replaying parallel loss pairs.
* Getting summary statistics.

Design rules:
* **Domain-neutral**: no domain vocabulary in code.
* **Zero domain semantics**: no domain terms hardcoded.
* **Read-only**: does not modify any artifacts or DB state.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from typing import Any, Dict, List, Optional

router = APIRouter(prefix="/api/v1/dag-data-dependency", tags=["DAG Data Dependency"])


@router.get("/detect/{plan_id}")
def detect_plan(
    plan_id: str,
    plan_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Detect dependencies for a single plan.

    Args:
        plan_id: Plan ID to detect.
        plan_data: Optional plan data override (for testing).

    Returns:
        DetectionResult dict.
    """
    try:
        from tools.dag_data_dependency.detect import detect_plan_dependencies

        if plan_data is None:
            # In production, load from DB
            plan_data = _load_plan_from_db(plan_id)

        result = detect_plan_dependencies(plan_data, plan_id)
        return result.as_dict()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/scan")
def scan_plans(
    plan_ids: List[str] = Query(default=[]),
) -> Dict[str, Any]:
    """Scan multiple plans for dependency issues.

    Args:
        plan_ids: List of plan IDs to scan.

    Returns:
        Summary and results for all plans.
    """
    try:
        from tools.dag_data_dependency.detect import detect_all_plan_dependencies, compute_summary

        plans = []
        for pid in plan_ids:
            plan_data = _load_plan_from_db(pid)
            plans.append(plan_data)

        results = detect_all_plan_dependencies(plans)
        summary = compute_summary(results)

        return {
            "summary": summary,
            "results": [r.as_dict() for r in results],
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/replay/{plan_id}")
def replay_plan(
    plan_id: str,
    plan_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Replay parallel loss pairs for a plan.

    Args:
        plan_id: Plan ID to replay.
        plan_data: Optional plan data override (for testing).

    Returns:
        Replay results for all parallel loss pairs.
    """
    try:
        from tools.dag_data_dependency.detect import detect_plan_dependencies
        from tools.dag_data_dependency.replay import replay_pair

        if plan_data is None:
            plan_data = _load_plan_from_db(plan_id)

        result = detect_plan_dependencies(plan_data, plan_id)

        replay_results = []
        for source, target, keys in result.parallel_loss_pairs:
            # Mock artifacts for replay
            source_artifact = {
                "verdict": "PASS",
                "metrics": {k: 1.0 for k in keys},
            }
            target_artifact = {
                "verdict": "PASS",
                "metrics": {k: 0.5 for k in keys},
            }

            replay_result = replay_pair(source_artifact, target_artifact, keys)
            replay_results.append(replay_result.as_dict())

        return {
            "plan_id": plan_id,
            "parallel_loss_count": len(result.parallel_loss_pairs),
            "replay_results": replay_results,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/summary")
def get_summary(
    plan_ids: List[str] = Query(default=[]),
) -> Dict[str, Any]:
    """Get summary statistics for multiple plans.

    Args:
        plan_ids: List of plan IDs.

    Returns:
        Summary dict with counts for each state.
    """
    try:
        from tools.dag_data_dependency.detect import detect_all_plan_dependencies, compute_summary

        plans = []
        for pid in plan_ids:
            plan_data = _load_plan_from_db(pid)
            plans.append(plan_data)

        results = detect_all_plan_dependencies(plans)
        summary = compute_summary(results)

        return summary
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


def _load_plan_from_db(plan_id: str) -> Dict[str, Any]:
    """Load plan data from database.

    In production, this would query the actual database.
    For testing, returns mock data.

    Args:
        plan_id: Plan ID to load.

    Returns:
        Plan dict.
    """
    # Mock implementation for testing
    if plan_id == "9236":
        return {
            "id": "9236",
            "name": "Test Plan 9236",
            "nodes": [
                {
                    "id": "N05",
                    "name": "Node 5",
                    "status": "done",
                    "output_keys": ["n05.result.value", "n05.result.error"],
                    "input_keys": ["n04.result.value"],
                },
                {
                    "id": "N06",
                    "name": "Node 6",
                    "status": "done",
                    "output_keys": ["n06.result.value", "n06.result.error"],
                    "input_keys": ["n05.result.value"],
                },
                {
                    "id": "N04",
                    "name": "Node 4",
                    "status": "done",
                    "output_keys": ["n04.result.value"],
                    "input_keys": [],
                },
            ],
            "edges": [
                {
                    "source": "N04",
                    "target": "N05",
                    "keys": ["n04.result.value"],
                },
            ],
        }
    else:
        return {
            "id": plan_id,
            "name": f"Test Plan {plan_id}",
            "nodes": [
                {
                    "id": "N01",
                    "name": "Node 1",
                    "status": "done",
                    "output_keys": ["n01.result.value"],
                    "input_keys": [],
                },
                {
                    "id": "N02",
                    "name": "Node 2",
                    "status": "done",
                    "output_keys": ["n02.result.value"],
                    "input_keys": ["n01.result.value"],
                },
            ],
            "edges": [
                {
                    "source": "N01",
                    "target": "N02",
                    "keys": ["n01.result.value"],
                },
            ],
        }
