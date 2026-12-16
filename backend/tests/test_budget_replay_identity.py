"""Cross-process reproducibility of synthetic budget telemetry, not cost validation."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from services.budget_adaptation import SimulatedTask, simulate_task_progress


BACKEND = Path(__file__).resolve().parents[1]


def _run_process(hash_seed: int, expression: str) -> str:
    code = (
        "import json; from dataclasses import asdict; "
        "from services.budget_adaptation import "
        "SimulatedTask, simulate_task_progress, run_budget_simulation; "
        "print(json.dumps(" + expression + ", sort_keys=True, allow_nan=False))"
    )
    env = dict(os.environ, PYTHONHASHSEED=str(hash_seed))
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in (str(BACKEND), env.get("PYTHONPATH")) if p
    )
    return subprocess.check_output(
        [sys.executable, "-c", code], cwd=BACKEND, env=env,
        text=True, timeout=60,
    )


@pytest.mark.parametrize("hash_seed", [1, 2, 42])
def test_telemetry_replay_is_independent_of_python_hash_seed(hash_seed):
    expr = "[asdict(s) for s in simulate_task_progress(SimulatedTask('sim_down_0', 0.8, 0.8, 0.9))]"
    assert json.loads(_run_process(hash_seed, expr)) == json.loads(_run_process(0, expr))


def test_distinct_task_ids_do_not_share_identical_noise():
    a = simulate_task_progress(SimulatedTask("a", 0.8, 0.8, 0.9))
    b = simulate_task_progress(SimulatedTask("b", 0.8, 0.8, 0.9))
    assert [s.intermediate_quality for s in a] != [s.intermediate_quality for s in b]


def test_campaign_seed_replays_decisions_and_metrics_across_processes():
    expr = "run_budget_simulation(n_tasks=10, seed=42)"
    assert json.loads(_run_process(1, expr)) == json.loads(_run_process(42, expr))
