#!/usr/bin/env python3
"""Launch uvicorn :8010 with socket-trust DATABASE_URL (psycopg3/SQLAlchemy2).

Platform PG tables are owned by role `postgres`; local unix-socket auth is
trust (kept as emergency channel per ops runbook). This restores the exact
service the dead PID 4109631 was providing, on the repaired tree 7749077e."""
import os

os.environ["DATABASE_URL"] = (
    "postgresql+psycopg://postgres@/tensorplatform?host=/var/run/postgresql")
os.environ["TORCH_DEVICE_BACKEND_AUTOLOAD"] = "0"
os.chdir("/root/tensor-ecosystem/TensorPlatform/backend")
os.execv(
    "/root/tensor-ecosystem/TensorPlatform/.venv/bin/python",
    ["/root/tensor-ecosystem/TensorPlatform/.venv/bin/python", "-m", "uvicorn",
     "main:app", "--host", "0.0.0.0", "--port", "8010", "--workers", "1",
     "--proxy-headers", "--root-path", "/tp"])
