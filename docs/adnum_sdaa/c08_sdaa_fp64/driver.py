#!/usr/bin/env python3
# Auto-generated pointer (m32152). The real driver is shared:
#   docs/adnum_sdaa/c07_c08_r3/run_sdaa.py  (in-container, SDAA)
#   docs/adnum_sdaa/c07_c08_r3/launch.py    (99-host launcher)
# This case: C08 fp64 (TensorDG @ 2aed01c092f0...)
import os, sys
os.environ.setdefault("ADNUM_CASE", "c08")
os.environ.setdefault("ADNUM_DTYPE", "fp64")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "c07_c08_r3"))
import run_sdaa
if __name__ == "__main__":
    run_sdaa.main()
