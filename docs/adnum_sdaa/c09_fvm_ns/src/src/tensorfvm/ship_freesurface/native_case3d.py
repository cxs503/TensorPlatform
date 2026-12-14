"""Run a fixed-hull water/air case with the native CPU or CUDA finite-volume solver."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from tensorfvm.native_vof3d import Boundary, FluidPair, PolyhedralVOF
from tensorfvm.openfoam_polymesh import read_polymesh
from tensorfvm.vof_sst3d import SSTInlet


def run(case, config, output, *, backend="cpu"):
    """Load a polyMesh and JSON settings and write fields in original cell order."""
    started = perf_counter()
    settings = json.loads(Path(config).read_text())
    end = float(settings["end_time"])
    interval = float(settings["write_interval"])
    max_dt = float(settings["max_dt"])
    cfl = float(settings.get("cfl", 0.55))
    if (
        not np.isfinite([end, interval, max_dt, cfl]).all()
        or min(end, interval, max_dt) <= 0
        or not 0 < cfl <= 1
    ):
        raise ValueError("positive finite time controls and CFL in (0, 1] required")
    mesh = read_polymesh(case)
    bc = {name: Boundary(**fields) for name, fields in settings["boundaries"].items()}
    solver = PolyhedralVOF(
        mesh,
        bc,
        backend=backend,
        initial_velocity=settings["initial_velocity"],
        waterline=settings.get("waterline", 0.0),
        fluids=FluidPair(**settings.get("fluids", {})),
        pressure_rtol=settings.get("pressure_rtol", 1e-9),
        compression=settings.get("compression", 1.0),
        momentum_scheme=settings.get("momentum_scheme", "upwind"),
        sst=SSTInlet(**settings["sst"]) if "sst" in settings else None,
    )
    engine = solver.backend
    engine.synchronize()
    initialized = perf_counter()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    (output / "settings.json").write_text(json.dumps(settings, indent=2))
    index = 0
    with (output / "history.jsonl").open("w", buffering=1) as history:
        while solver.time < end:
            index += 1
            target = min(index * interval, end)
            while solver.time < target:
                remaining = target - solver.time
                dt = min(max_dt, solver.stable_dt(cfl), remaining)
                diagnostics = solver.step(dt)
                diagnostics.update(
                    step=solver.iterations,
                    max_speed=float(engine.xp.linalg.norm(solver.U, axis=1).max()),
                )
                history.write(json.dumps(diagnostics, allow_nan=False) + "\n")
                if dt == remaining:
                    solver.time = target
            np.save(output / f"alpha-{index:03}.npy", engine.host(solver.alpha))
            print(f"t={target:g} s, step {solver.iterations}, output {index}", flush=True)
    engine.synchronize()
    advanced = perf_counter()
    pressure = solver.p.copy()
    extra = {}
    if solver.sst is not None:
        pressure -= 2 / 3 * solver.rho * solver.sst.k
        extra = dict(
            k=solver.sst.k,
            omega=solver.sst.omega,
            nu_t_lagged=solver.sst.nu_t,
            modified_p_rgh=solver.p,
        )
    fields = dict(
        alpha=solver.alpha,
        U=solver.U,
        p_rgh=pressure,
        flux=solver.flux,
        time=solver.time,
        **extra,
    )
    np.savez_compressed(
        output / "final.npz", **{name: engine.host(value) for name, value in fields.items()}
    )
    engine.synchronize()
    finished = perf_counter()
    timing = dict(
        backend=engine.name,
        cells=mesh.n_cells,
        steps=solver.iterations,
        simulated_seconds=solver.time,
        mesh_and_initialization_s=initialized - started,
        advancement_and_snapshots_s=advanced - initialized,
        final_write_s=finished - advanced,
        run_wall_s=finished - started,
    )
    if backend == "cuda":
        runtime = engine.xp.cuda.runtime
        device = runtime.getDeviceProperties(runtime.getDevice())
        timing.update(
            device=device["name"].decode(),
            cuda_runtime=runtime.runtimeGetVersion(),
            cupy_version=engine.xp.__version__,
        )
    (output / "timing.json").write_text(json.dumps(timing, indent=2, allow_nan=False))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", help="case or constant/polyMesh directory")
    parser.add_argument(
        "settings", help="JSON with time controls, velocity, fluids and named patches"
    )
    parser.add_argument("output", help="new output directory")
    parser.add_argument("--backend", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    run(args.case, args.settings, args.output, backend=args.backend)


if __name__ == "__main__":
    main()
