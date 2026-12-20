"""Materialize the exact inspected blobs from a local Git object database."""
from pathlib import Path
import json
import re
import subprocess
import sys

inputs = json.loads(Path(__file__).with_name("inputs.json").read_bytes())
target = Path(sys.argv[1]).resolve()
target.mkdir()
for name, oid in inputs["blobs"].items():
    path = (target / name).resolve()
    if not path.is_relative_to(target) or not re.fullmatch("[0-9a-f]{40}", oid):
        raise ValueError("Unsafe manifest entry")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(subprocess.check_output(["git", "cat-file", "blob", oid]))
