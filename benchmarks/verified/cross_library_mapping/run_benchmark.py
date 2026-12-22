#!/usr/bin/env python3
"""Cross-library conservative mapping primitive — acceptance benchmark (C1..C6).

Run::

    python -m benchmarks.verified.cross_library_mapping.run_benchmark

Writes ``results.json`` (every criterion with its number, threshold, verdict and
artifacts), ``verdict.json`` (PASS/FAIL), and the figures.  All numbers are
recomputed from the operator — zero hand-copied.

The case is synthetic and domain-free: a unit square, two uniform box grids, and
analytic fields.  What is being verified is the *infrastructure* — a conservative
mapping primitive that transfers a conserved quantity between two discretisations
(e.g. a DEM particle field and a RANS flow field) with three declared modes and a
machine-checkable cross-scale error bound.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.cross_library_mapping import run_verification  # noqa: E402
from tools.cross_library_mapping.primitive import (  # noqa: E402
    CrossLibraryConservativeMap,
    MappingMode,
    _uniform_mesh,
)
from tools.field_mapper import l2_relative_error  # noqa: E402

HERE = Path(__file__).resolve().parent
FIGDIR = HERE / "figures"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, text=True, timeout=10
        )
        return out.stdout.strip() if out.returncode == 0 else "unknown"
    except Exception:  # pragma: no cover - environment without git
        return "unknown"


def _field_contour_figure() -> Path:
    """Field-map contour: source, mapped, and pointwise difference (vwa, 1:4)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    src = _uniform_mesh(16)
    dst = _uniform_mesh(64)
    mapper = CrossLibraryConservativeMap(src, dst, MappingMode.VWA)
    c = src.centers
    values = 2.0 + np.sin(np.pi * c[:, 0]) * np.cos(np.pi * c[:, 1])
    mapped = mapper.apply(values)
    # analytic field at the destination centres (the accuracy reference)
    dc = dst.centers
    ref = 2.0 + np.sin(np.pi * dc[:, 0]) * np.cos(np.pi * dc[:, 1])

    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for ax, field, title in zip(
        axes,
        [values, mapped, mapped - ref],
        [f"source ({src.n_cells} cells)", f"mapped ({dst.n_cells} cells)", "mapped − analytic"],
    ):
        pts = src.centers if field.size == src.n_cells else dst.centers
        im = ax.scatter(pts[:, 0], pts[:, 1], c=field, s=8, cmap="viridis")
        fig.colorbar(im, ax=ax, fraction=0.046)
        ax.set_title(title)
        ax.set_aspect("equal")
    fig.suptitle("Conservative map (vwa): 2 + sin(πx)·cos(πy), 16×16 → 64×64")
    fig.tight_layout()
    out = FIGDIR / "field_map_contour.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def _cross_scale_figure() -> Path:
    """Cross-scale convergence: epsilon_L2 vs resolution ratio (log-log)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from tools.cross_library_mapping.verification import _cell_average_reference, _density_field

    study = run_verification()["study"]
    ratios = [p["ratio"] for p in study["points"]]
    l2 = [p["epsilon_l2"] for p in study["points"]]
    eps_g = [p["epsilon_global"] for p in study["points"]]

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.loglog(ratios, l2, "o-", label="epsilon_L2 (vs cell-average reference)")
    ax.loglog(ratios, eps_g, "s--", label="epsilon_global (conservation)")
    ax.axhline(0.02, color="r", ls=":", label="C2/C4 ceiling 2 %")
    ax.set_xlabel("resolution ratio (source : destination)")
    ax.set_ylabel("relative error")
    ax.set_title("Cross-scale convergence 1:1 → 1:100 (vwa mode)")
    ax.legend()
    ax.grid(True, which="both", ls=":", alpha=0.4)
    fig.tight_layout()
    out = FIGDIR / "cross_scale_convergence.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-figure", action="store_true", help="skip figure generation")
    args = parser.parse_args()

    FIGDIR.mkdir(parents=True, exist_ok=True)
    verdict = run_verification()

    figures: List[Dict[str, str]] = []
    if not args.no_figure:
        for path in (_field_contour_figure(), _cross_scale_figure()):
            figures.append({"name": path.name, "path": str(path.relative_to(ROOT)), "sha256": _sha256_file(path)})

    results = {
        "case_id": "IN422-W4-N07-CROSS-LIBRARY-CONSERVATIVE-MAP",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_commit": _git_commit(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "all_passed": verdict["all_passed"],
        "reports": verdict["reports"],
        "study": verdict["study"],
        "thresholds": verdict["thresholds"],
        "figures": figures,
    }

    (HERE / "results.json").write_text(json.dumps(results, indent=2, sort_keys=True))
    (HERE / "verdict.json").write_text(
        json.dumps(
            {
                "case_id": results["case_id"],
                "all_passed": results["all_passed"],
                "criteria": {r["criterion"]: r["passed"] for r in results["reports"]},
                "generated_at": results["generated_at"],
            },
            indent=2,
            sort_keys=True,
        )
    )

    print(f"all_passed={results['all_passed']}")
    for r in results["reports"]:
        print(f"  {r['criterion']:20s} {r['value']:.6e} {'PASS' if r['passed'] else 'FAIL'}")
    print(f"results -> {HERE / 'results.json'}")
    print(f"verdict -> {HERE / 'verdict.json'}")
    return 0 if results["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
