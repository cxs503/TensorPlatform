"""Verify the real reference-anchor router survives the platform-core move."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

BACKEND = Path(__file__).resolve().parents[1]
PROBE = """
import importlib
import sys
from pathlib import Path

old = "api.domain.reference_anchors"
new = "api.core.reference_anchors"
for name in sys.argv[1:]:
    importlib.import_module(name)
legacy = importlib.import_module(old)
core = importlib.import_module(new)
from api.domain import reference_anchors, reference_anchors_router
assert legacy is core is reference_anchors
assert reference_anchors_router is core.router
assert Path(core.__file__).resolve() == Path("api/core/reference_anchors.py").resolve()
assert not Path("api/domain/reference_anchors.py").exists()
routes = {(r.path, method) for r in core.router.routes for method in r.methods}
assert routes == {
    ("/reference-anchors", "GET"), ("/reference-anchors", "POST"),
    ("/reference-anchors/{slug}", "GET"),
    ("/reference-anchors/{slug}", "PUT"),
    ("/reference-anchors/{slug}", "DELETE"),
    ("/reference-anchors/adjudicate", "POST"),
    ("/reference-anchors/adjudicate", "GET"),
    ("/reference-anchors/retrospective", "GET"),
    ("/reference-anchors/retrospective/summary", "GET"),
}
from schemas.reference_anchors import AdjudicatorRequest
result = core.post_adjudicate(AdjudicatorRequest(threshold=1.0, u_ref=0.4, k=2))
assert result.verdict == "PASS"
assert result.effective_floor == 0.8
"""

@pytest.mark.parametrize("order", [
    ("api.domain.reference_anchors", "api.core.reference_anchors"),
    ("api.core.reference_anchors", "api.domain.reference_anchors"),
])
def test_reference_anchor_import_and_router_identity(order):
    result = subprocess.run(
        [sys.executable, "-c", PROBE, *order],
        cwd=BACKEND,
        env={**os.environ, "PYTHONPATH": str(BACKEND)},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
