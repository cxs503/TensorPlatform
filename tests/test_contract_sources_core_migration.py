"""Exercise the real contract implementation and registry in fresh interpreters."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"

PROBE = """
import importlib
import sys
from pathlib import Path

old = "api.domain.contract_sources"
new = "api.core.contract_sources"
for name in sys.argv[1:]:
    importlib.import_module(name)
legacy = importlib.import_module(old)
core = importlib.import_module(new)
from api.domain import contract_sources
from api.domain.contract_sources import EventConsumer
from api.core.domain_bindings import bind_declared, _declarations

assert legacy is core is contract_sources
assert EventConsumer is core.EventConsumer
assert Path(core.__file__).resolve() == Path("api/core/contract_sources.py").resolve()
assert not Path("api/domain/contract_sources.py").exists()
bindings = _declarations()
names = [name for name in bindings if name.startswith("contracts.")]
assert len(names) == 8
for name in names:
    target = bindings[name]["target"]
    assert target.startswith(old + ":")
    assert bind_declared(name) is getattr(core, target.split(":")[1])

doc = core.task_vocabulary_contract()
consumer = core.TaskVocabularyConsumer(doc)
assert len(consumer.table) == 100
assert core.diff_task_vocabulary(doc, consumer) == []
assert core.diff_event_schemas(core.event_schema_contract(1), core.event_schema_contract(2)) == []
registry = core.capability_registry_contract()
checker = core.RegistryCompletenessChecker(registry)
assert core.diff_registry(registry, checker) == []
assert checker.orphans() == []
"""


@pytest.mark.parametrize("order", [
    ("api.domain.contract_sources", "api.core.contract_sources"),
    ("api.core.contract_sources", "api.domain.contract_sources"),
])
def test_contract_source_import_compatibility(order):
    result = subprocess.run(
        [sys.executable, "-c", PROBE, *order],
        cwd=BACKEND,
        env={**os.environ, "PYTHONPATH": str(BACKEND)},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
