"""Command-line interface.

Usage:
    python -m gradcheck selftest                 # synthetic suite (no deps)
    python -m gradcheck run CASE.json [CASE2 ...] -o results.json
    python -m gradcheck run --dir cases/ -o results.json

Exit code 0 iff every case passes its predeclared threshold.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cases import run_spec_file
from .core import gradcheck, step_convergence
from .synthetic import BUILDER_REGISTRY


def _selftest() -> int:
    """Run the built-in synthetic suite; returns 0 iff all pass."""
    results = []
    for builder_name, builder in BUILDER_REGISTRY.items():
        if builder_name == "chain_operator":
            continue  # exercised via case specs (needs operator ref)
        f, x0, meta = builder()
        res = gradcheck(f, x0, name=f"synthetic:{builder_name}")
        results.append(res.to_dict())
    # saturated response: gradient is exactly zero where saturated -> the
    # robust relative error is still well defined (AD and FD agree at 0).
    ok = all(r["passed"] for r in results)
    print(json.dumps({"selftest": results, "all_passed": ok}, indent=2))
    return 0 if ok else 1


def _run(specs, out_path) -> int:
    all_results = []
    for s in specs:
        res = run_spec_file(s)
        all_results.append(res)
        gc = res["gradcheck"]
        print(f"[{'PASS' if res['passed'] else 'FAIL'}] {res['name']}: "
              f"rel={gc['rel_err']:.3e} abs={gc['abs_err']:.3e} "
              f"(threshold {gc['threshold']:.0e}, h={gc['h']:.0e})")
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(all_results, fh, indent=2)
        print(f"results written to {out_path}")
    ok = all(r["passed"] for r in all_results)
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gradcheck")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest", help="run the synthetic suite")
    p_run = sub.add_parser("run", help="run case-spec JSON files")
    p_run.add_argument("specs", nargs="*", help="case spec JSON files")
    p_run.add_argument("--dir", help="directory of case spec JSON files")
    p_run.add_argument("-o", "--out", help="write results JSON here")
    args = ap.parse_args(argv)

    if args.cmd == "selftest":
        return _selftest()
    specs = list(args.specs)
    if args.dir:
        specs += sorted(str(p) for p in Path(args.dir).glob("*.json"))
    if not specs:
        ap.error("no case specs given")
    return _run(specs, args.out)


if __name__ == "__main__":
    sys.exit(main())
