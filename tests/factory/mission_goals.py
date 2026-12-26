"""Executable acceptance criteria for positive Mission API submissions."""
from inspect import getfile
from pathlib import Path

from services.criteria_computability import extract_criteria_tuple


def measured_goal(summary: str, metric: str, target: int, command: str) -> str:
    # Fence the whole command so the parser must preserve its arguments.
    goal = f"Verify\n```sh\n{command}\n```\nMetric {metric}: == {target}\n{summary}"
    assert extract_criteria_tuple(goal).to_dict() == {
        "measured_variable": metric,
        "comparison_direction": "==",
        "threshold": str(target),
        "verification_command": command,
    }
    return goal


def regression_goal(summary: str, check) -> str:
    """Name the actual regression and measure the exit code of its pytest run."""
    module = Path(getfile(check)).name
    command = f"python -m pytest -q tests/factory/{module}::{check.__name__}"
    return measured_goal(summary, "pytest_exit_code", 0, command)
