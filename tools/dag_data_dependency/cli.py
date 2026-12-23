"""CLI interface for DAG data dependency detection.

Usage::

    python -m tools.dag_data_dependency detect --plan-id 9236
    python -m tools.dag_data_dependency scan --plan-ids 9236 9237 9238
    python -m tools.dag_data_dependency replay --plan-id 9236
    python -m tools.dag_data_dependency summary --plan-ids 9236 9237

Design rules:
* **Domain-neutral**: no domain vocabulary in code.
* **Deterministic**: same input → same output.
* **Lightweight**: pure functions, no DB access (uses JSON files or API).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


def main(argv: Optional[List[str]] = None):
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="python -m tools.dag_data_dependency",
        description="DAG data dependency detection and replay",
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # detect command
    detect_parser = subparsers.add_parser("detect", help="Detect dependencies for a plan")
    detect_parser.add_argument("--plan-id", required=True, help="Plan ID to detect")
    detect_parser.add_argument("--plan-file", help="Path to plan JSON file")
    detect_parser.add_argument("--out", help="Output file path (default: stdout)")

    # scan command
    scan_parser = subparsers.add_parser("scan", help="Scan multiple plans")
    scan_parser.add_argument("--plan-ids", nargs="+", help="List of plan IDs")
    scan_parser.add_argument("--plan-dir", help="Directory containing plan JSON files")
    scan_parser.add_argument("--out", help="Output file path (default: stdout)")

    # replay command
    replay_parser = subparsers.add_parser("replay", help="Replay parallel loss pairs")
    replay_parser.add_argument("--plan-id", required=True, help="Plan ID to replay")
    replay_parser.add_argument("--plan-file", help="Path to plan JSON file")
    replay_parser.add_argument("--out", help="Output file path (default: stdout)")

    # summary command
    summary_parser = subparsers.add_parser("summary", help="Summary of all plans")
    summary_parser.add_argument("--plan-ids", nargs="+", help="List of plan IDs")
    summary_parser.add_argument("--plan-dir", help="Directory containing plan JSON files")
    summary_parser.add_argument("--out", help="Output file path (default: stdout)")

    args = parser.parse_args(argv)

    if args.command == "detect":
        run_detect(args)
    elif args.command == "scan":
        run_scan(args)
    elif args.command == "replay":
        run_replay(args)
    elif args.command == "summary":
        run_summary(args)
    else:
        parser.print_help()
        sys.exit(1)


def load_plan(plan_id: Optional[str] = None, plan_file: Optional[str] = None) -> Dict[str, Any]:
    """Load plan data from file or ID.

    Args:
        plan_id: Plan ID to look up.
        plan_file: Path to plan JSON file.

    Returns:
        Plan dict.
    """
    if plan_file:
        with open(plan_file, "r") as f:
            return json.load(f)
    elif plan_id:
        # Try to load from standard location
        plan_path = Path(f"/tmp/plan_{plan_id}.json")
        if plan_path.exists():
            with open(plan_path, "r") as f:
                return json.load(f)
        # Return mock data for testing
        return get_mock_plan(plan_id)
    else:
        raise ValueError("Either plan_id or plan_file must be provided")


def get_mock_plan(plan_id: str) -> Dict[str, Any]:
    """Get mock plan data for testing.

    Args:
        plan_id: Plan ID.

    Returns:
        Mock plan dict.
    """
    if plan_id == "9236":
        # Plan 9236: N06→N05 should be PARALLEL_LOSS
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
                    "input_keys": ["n05.result.value"],  # Implicit dependency on N05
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
                # Note: No edge N05→N06 declared, but N06 depends on N05
            ],
        }
    elif plan_id == "consistent_plan":
        # Fully consistent plan with a sink node
        return {
            "id": "consistent_plan",
            "name": "Consistent Plan",
            "nodes": [
                {"id": "N01", "output_keys": ["k1"], "input_keys": []},
                {"id": "N02", "output_keys": ["k2"], "input_keys": ["k1"]},
                {"id": "N03", "output_keys": ["k3"], "input_keys": ["k2"]},
                {"id": "N04", "output_keys": [], "input_keys": ["k3"]},  # Sink
            ],
            "edges": [
                {"source": "N01", "target": "N02", "keys": ["k1"]},
                {"source": "N02", "target": "N03", "keys": ["k2"]},
                {"source": "N03", "target": "N04", "keys": ["k3"]},
            ],
        }
    elif plan_id == "missing_edge_plan":
        # Missing edge: N02 needs k2, but no one produces it
        return {
            "id": "missing_edge_plan",
            "name": "Missing Edge Plan",
            "nodes": [
                {"id": "N01", "output_keys": ["k1"], "input_keys": []},
                {"id": "N02", "output_keys": ["k2"], "input_keys": ["k2"]},
            ],
            "edges": [],
        }
    elif plan_id == "orphan_output_plan":
        # Orphan output: N01 produces k1, but no one consumes it
        return {
            "id": "orphan_output_plan",
            "name": "Orphan Output Plan",
            "nodes": [
                {"id": "N01", "output_keys": ["k1"], "input_keys": []},
                {"id": "N02", "output_keys": ["k2"], "input_keys": []},
            ],
            "edges": [],
        }
    else:
        # Default fallback
        return {
            "id": plan_id,
            "name": f"Test Plan {plan_id}",
            "nodes": [
                {"id": "N01", "output_keys": ["n01.result.value"], "input_keys": []},
                {"id": "N02", "output_keys": ["n02.result.value"], "input_keys": ["n01.result.value"]},
            ],
            "edges": [
                {"source": "N01", "target": "N02", "keys": ["n01.result.value"]},
            ],
        }


def generate_mock_plans(count: int = 10) -> List[Dict[str, Any]]:
    """Generate a set of mock plans covering all 4 states.

    Args:
        count: Number of plans to generate.

    Returns:
        List of plan dicts.
    """
    plans = []
    states = ["consistent", "parallel_loss", "missing_edge", "orphan_output"]
    for i in range(count):
        state = states[i % 4]
        if state == "consistent":
            plans.append(get_mock_plan("consistent_plan"))
        elif state == "parallel_loss":
            plans.append(get_mock_plan("9236"))
        elif state == "missing_edge":
            plans.append(get_mock_plan("missing_edge_plan"))
        elif state == "orphan_output":
            plans.append(get_mock_plan("orphan_output_plan"))
    return plans


def run_detect(args: argparse.Namespace):
    """Run detection for a single plan."""
    from .detect import detect_plan_dependencies, DependencyState

    plan = load_plan(args.plan_id, args.plan_file)
    result = detect_plan_dependencies(plan, args.plan_id)

    output = result.as_dict()
    output_str = json.dumps(output, indent=2, ensure_ascii=False)

    if args.out:
        with open(args.out, "w") as f:
            f.write(output_str)
        print(f"Detection result written to {args.out}")
    else:
        print(output_str)

    # Exit with non-zero if PARALLEL_LOSS or MISSING_EDGE detected
    if result.state in (DependencyState.PARALLEL_LOSS, DependencyState.MISSING_EDGE):
        sys.exit(1)


def run_scan(args: argparse.Namespace):
    """Scan multiple plans."""
    from .detect import detect_all_plan_dependencies, compute_summary

    plan_ids = args.plan_ids or []
    plans = []
    for pid in plan_ids:
        plan = load_plan(pid)
        plans.append(plan)

    results = detect_all_plan_dependencies(plans)
    summary = compute_summary(results)

    output = {
        "summary": summary,
        "results": [r.as_dict() for r in results],
    }
    output_str = json.dumps(output, indent=2, ensure_ascii=False)

    if args.out:
        with open(args.out, "w") as f:
            f.write(output_str)
        print(f"Scan results written to {args.out}")
    else:
        print(output_str)


def run_replay(args: argparse.Namespace):
    """Run replay for parallel loss pairs."""
    from .detect import detect_plan_dependencies, DependencyState
    from .replay import replay_pair

    plan = load_plan(args.plan_id, args.plan_file)
    result = detect_plan_dependencies(plan, args.plan_id)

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

    output = {
        "plan_id": args.plan_id,
        "parallel_loss_count": len(result.parallel_loss_pairs),
        "replay_results": replay_results,
    }
    output_str = json.dumps(output, indent=2, ensure_ascii=False)

    if args.out:
        with open(args.out, "w") as f:
            f.write(output_str)
        print(f"Replay results written to {args.out}")
    else:
        print(output_str)


def run_summary(args: argparse.Namespace):
    """Run summary for multiple plans."""
    from .detect import detect_all_plan_dependencies, compute_summary

    plan_ids = args.plan_ids or []
    plans = []
    for pid in plan_ids:
        plan = load_plan(pid)
        plans.append(plan)

    results = detect_all_plan_dependencies(plans)
    summary = compute_summary(results)

    output_str = json.dumps(summary, indent=2, ensure_ascii=False)

    if args.out:
        with open(args.out, "w") as f:
            f.write(output_str)
        print(f"Summary written to {args.out}")
    else:
        print(output_str)


if __name__ == "__main__":
    main()
