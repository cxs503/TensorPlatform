"""CPU FP64 physical checks using native TensorLBM and IceDEM. No solver edits."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import torch

import adbench as ab
from validate_matched import require, PINS


def audit_lbm(n):
    from run_c13 import make_circle_cpu
    from tensorlbm.boundary.bfl_linearization import BFLLinearization, rollout, collision, stream
    from tensorlbm.d2q9 import equilibrium

    op, f, s, wall = make_circle_cpu(n, BFLLinearization, equilibrium)
    zeros = torch.zeros_like(s)
    rest = equilibrium(torch.ones_like(s), zeros, zeros)
    quiet = rollout(op, rest, s, wall, 12)
    steady = float((quiet-rest).abs().max())
    require(steady < 1e-12, "quiescent equilibrium drift")
    # Move the radius through the nearest grid node and rebuild the operator.
    shift = 1.01 * s.flatten()[s.abs().argmin()]
    moved = s - shift
    changed = int(((moved < 0) != op.solid).sum())
    require(changed > 0, "missing topology event")
    for operation in (
        lambda: rollout(op, f, moved, wall, 1),
        lambda: rollout(op, f, s, wall, 1, backend="fd", fd_step=abs(float(shift)),
                        direction=(torch.zeros_like(f), torch.ones_like(s)*shift.sign(), torch.zeros_like(wall))),
    ):
        try:
            operation()
        except ValueError as exc:
            if "topology" not in str(exc):
                raise
        else:
            raise ArithmeticError("accepted cross-topology derivative")
    updated = BFLLinearization(moved < 0)
    after = rollout(updated, f, moved, wall, 12)
    before = rollout(op, f, s, wall, 12)
    # Algebraic mass ledger for each step. A closed ledger does not imply zero drift.
    q = f
    ledger = []
    mask = ~op.solid
    for _ in range(12):
        post = collision(q, op.solid, .8)
        adv = stream(post)
        result = op.value(adv, post, s, wall)
        row = dict(collision=float((post-q).sum()), streaming=float((adv-post).sum()),
                   boundary=float((result-adv).sum()), fluid=float((result-q)[:, mask].sum()))
        require(max(abs(row[k]) for k in ("collision", "streaming")) < 1e-10, "bulk drift")
        ledger.append(row)
        q = result
    require(torch.equal(before, q), "rollout reproduction")
    full = float((q-f).sum())
    fluid = float((q-f)[:, mask].sum())
    require(abs(full - sum(t["boundary"] for t in ledger)) < 1e-9, "all-node ledger")
    require(abs(fluid - sum(t["fluid"] for t in ledger)) < 1e-9, "fluid ledger")
    return dict(n=n, steady_max_abs=steady, changed_nodes=changed, radius_shift=float(shift),
                old_mask_rejected=True, fd_crossing_rejected=True,
                rebuilt_field_change=float((after-before).abs().max()),
                full_delta=full, fluid_delta=fluid, fluid_relative=fluid/float(f[:, mask].sum()),
                fluid_mass_check="PASS" if abs(fluid) <= 1e-9 else "DRIFT", steps=ledger)


def ice(speed, dt):
    from tensordem.dem import DEMConfig, IceDEM

    cfg = DEMConfig(nx=2, ny=2, fix_edges=False, contact_damping=0., drag=0., tool_gap=1.,
                    dt=dt, shear_breaking_strain=1., contact_stiffness=20000.)
    m = IceDEM(cfg)
    axis = m.positions.sign()
    axis[:, 1] = 0
    m.velocities = axis * speed
    initial = m.mechanical_energy()["mechanical_J"]
    i, j = m.pairs.T
    history = []
    max_momentum = 0.
    max_contact = 0.
    for t in range(round(.032/dt)):
        # Detect contacts evaluated by this step, strictly after a previous rupture.
        gap = torch.linalg.vector_norm(m.positions[j]-m.positions[i], dim=1) - 2*cfg.radius
        contact = torch.where((gap < 0) & ~m.alive & m.bonded)[0].tolist()
        if contact:
            max_contact = max(max_contact, m.mechanical_energy()["pair_contact_J"])
        m.step(external_forces=-12*axis)
        max_momentum = max(max_momentum, float((cfg.mass*m.velocities.sum(0)).abs().max()))
        state = [torch.where(~m.alive & m.bonded)[0].tolist(), contact]
        if not history or history[-1][1:] != state:
            history.append([t, *state])
    final = m.mechanical_energy()["mechanical_J"]
    a = m.accounting
    residual = (final - initial - a["external_work_J"] + a["fracture_release_J"]
                - a["pair_contact_acquired_J"])
    events = m.fracture_events()
    require(len(events) == len(set(e["pair_index"] for e in events)), "duplicate events")
    require(abs(sum(e["released_spring_energy_J"] for e in events)
                - a["fracture_release_J"]) < 1e-12, "fracture ledger")
    require(a["tool_work_J"] == a["damping_dissipation_J"] == 0, "unexpected work")
    return m.positions[1, 0], dict(history=history, events=events, max_contact_J=max_contact,
                                  max_momentum_Ns=max_momentum, energy_defect_J=residual,
                                  initial_J=initial, final_J=final, accounting=a)


def audit_dem(dt):
    # Forward duals propagate through the actual no_grad step on a fixed event history.
    speed = torch.tensor(.32, dtype=torch.float64)
    h = 1e-6
    with torch.autograd.forward_ad.dual_level():
        dual = torch.autograd.forward_ad.make_dual(speed, torch.ones_like(speed))
        out, evidence = ice(dual, dt)
        x, tangent = torch.autograd.forward_ad.unpack_dual(out)
        require(tangent is not None and abs(float(tangent)) > 1e-8, "missing tangent")
        ad = float(tangent)
    plus, upper = ice(speed+h, dt)
    minus, lower = ice(speed-h, dt)
    require(upper["history"] == evidence["history"] == lower["history"], "event branch changed")
    fd = float((plus-minus)/(2*h))
    require(math.isclose(ad, fd, rel_tol=1e-6, abs_tol=1e-10), "terminal derivative")
    nonlinear = [row for row in evidence["history"] if row[-1]]
    require(len(evidence["events"]) >= 2 and nonlinear and evidence["max_contact_J"] > 0,
            "multi-bond break and post-break contact required")
    require(evidence["max_momentum_Ns"] < 1e-12, "linear momentum")
    return dict(dt=dt, x_m=float(x), dx_dspeed=ad, fd=fd, fd_step=h, **evidence)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", choices=("C13", "C15"))
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    torch.set_num_threads(1)
    if args.case == "C13":
        sha, pkg = PINS["C13"]["source"], "tensorlbm"
    else:
        sha, pkg = "aaab03322b074fc6275c8b48d87810915df28f13", "tensordem"
    root = Path(ab.use_source(args.case, "Tensor"+pkg[6:].upper()+"-"+sha[:12], sha))
    with args.out.open("x") as fp:
        if args.case == "C13":
            rows = [audit_lbm(n) for n in (16, 32, 64, 128)]
        else:
            rows = [audit_dem(dt) for dt in (.0002, .0001, .00005)]
            e = [abs(r["energy_defect_J"]) for r in rows]
            require(e[0] > e[1] > e[2], "energy defect did not decrease under refinement")
        hashes = {}
        for name, module in tuple(sys.modules.items()):
            if name.startswith(pkg+".") and getattr(module, "__file__", None):
                p = Path(module.__file__).resolve()
                hashes[str(p.relative_to(root.resolve()))] = hashlib.sha256(p.read_bytes()).hexdigest()
        require(hashes, "no imported modules")
        print(json.dumps(dict(case=args.case, source=sha, torch=torch.__version__, device="cpu",
                              dtype="fp64", modules=hashes, results=rows),
                         indent=2, allow_nan=False), file=fp)


if __name__ == "__main__":
    main()
