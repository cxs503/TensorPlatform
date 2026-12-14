#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quick check: does /work/src_repo have the pinned source? (m32106)"""
import json, os, sys
from pathlib import Path

out = {}
src = Path("/work/src_repo")
out["src_exists"] = src.exists()
out["src_listing"] = sorted([str(p.relative_to(src)) for p in src.rglob("*")])[:30] if src.exists() else []
out["element_energy_ad"] = (src / "src" / "tensorfem" / "element_energy_ad.py").exists()
out["beam_large_deflection"] = (src / "src" / "tensorfem" / "beam_large_deflection.py").exists()
out["cwd"] = str(Path.cwd())
out["out_dir"] = str(Path("/out"))
with open("/out/check_out.json", "w") as f:
    json.dump(out, f, indent=2)
print(json.dumps(out, indent=2))
print("CHECK_DONE")
