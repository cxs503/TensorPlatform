#!/usr/bin/env python3
"""C11 SDAA sequence: op 65536 FP64 (A3 NOT_RUN, budget) + op FP32 control.

Two campaign invocations into separate out dirs (merge-safe).
"""
import sys

import run_campaign


def run(argv):
    sys.argv = argv
    run_campaign.main()


run(["run_campaign.py", "--device", "sdaa", "--dtype", "fp64",
     "--levels", "op", "--op-sizes", "65536",
     "--skip", "op:A3:65536", "--out", "/out/fp64"])
run(["run_campaign.py", "--device", "sdaa", "--dtype", "fp32",
     "--levels", "op", "--out", "/out/fp32"])
print("SEQUENCE_DONE", flush=True)
