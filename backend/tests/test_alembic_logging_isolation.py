"""In-process Alembic inspection must not silence application audit loggers."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

BACKEND = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name,level", [
    ("services.experiment_audit", "WARNING"),
    ("foundation.experiment", "INFO"),
])
def test_alembic_preserves_existing_application_logger(tmp_path, name, level):
    # Run in a child process: fileConfig also changes root handlers and levels.
    # Use a real SQLite connection and the actual Alembic environment, but no
    # schema upgrade or production database access is needed for this regression.
    script = '''
import logging
import sys
from alembic import command
from alembic.config import Config

ini, url, name, level = sys.argv[1:]
logger = logging.getLogger(name)
logger.setLevel(getattr(logging, level))
records = []
class Capture(logging.Handler):
    def emit(self, record):
        records.append(record)
logger.addHandler(Capture())
logger.propagate = False
logger.log(getattr(logging, level), "before")
cfg = Config(ini)
cfg.set_main_option("sqlalchemy.url", url)
command.current(cfg)
logger.log(getattr(logging, level), "after")
assert [r.getMessage() for r in records] == ["before", "after"], (logger.disabled, records)
assert all(r.name == name for r in records)
'''
    url = f"sqlite:///{tmp_path / 'audit.db'}"
    result = subprocess.run(
        [sys.executable, "-c", script, str(BACKEND / "alembic.ini"), url, name, level],
        cwd=BACKEND, env={**os.environ, "DATABASE_URL": url},
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
