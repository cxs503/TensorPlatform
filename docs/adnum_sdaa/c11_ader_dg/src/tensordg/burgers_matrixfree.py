"""Matrix-free Newton linear corrections for the periodic Burgers DG operator."""
import math

import numpy as np
import torch
from torch.func import jvp


def matrixfree_correction(op, u, residual, dt, *, backend="ad", rtol=1e-10):
    """Solve (I-dt/2 L'(u)) du=-residual without assembling a global matrix.

    The shared block-Jacobi preconditioner uses analytic local diagonal blocks.
    AD refers to the operator action, not an entirely AD-derived preconditioner.
    FD uses direction-normalized central perturbations. Fail closed on GMRES
    failure or a recomputed unpreconditioned linear residual above tolerance.
    """
    from scipy.sparse.linalg import LinearOperator, gmres
    if backend not in {"analytic", "ad", "fd"}:
        raise ValueError("unknown matrix-free backend")
    if not (0 < rtol < 1 and math.isfinite(dt) and dt > 0):
        raise ValueError("invalid linear solver controls")
    if (u.shape != (op.n, op.m) or u.dtype != torch.float64 or u.device.type != "cpu"
            or residual.shape != u.shape or residual.dtype != u.dtype or residual.device != u.device):
        raise ValueError("expected matching CPU FP64 modal coefficients and residual")
    if not bool(torch.isfinite(u).all() and torch.isfinite(residual).all()):
        raise ValueError("non-finite matrix-free inputs")
    u = u.detach()
    blocks = op._analytic(u) if backend == "analytic" else None
    center = blocks[:, 1] if blocks is not None else op._analytic(u, diagonal_only=True)
    diagonal = torch.eye(op.m, dtype=u.dtype) - .5*dt*center
    # Each Newton correction has a fixed preconditioner: factor it once.
    lu, pivots = torch.linalg.lu_factor(diagonal)
    del center, diagonal
    size = u.numel()
    count = 0

    def action(v):
        q = torch.from_numpy(np.asarray(v)).reshape_as(u)
        if backend == "analytic":
            neighbors = torch.stack((q.roll(1, 0), q, q.roll(-1, 0)), 1)
            z = torch.einsum("csij,csj->ci", blocks, neighbors)
        elif backend == "ad":
            z = jvp(op.rhs, (u,), (q,))[1]
        else:
            scale = float(q.abs().max())
            if scale == 0:
                return np.zeros_like(v)
            eps = 1e-5*max(1., float(u.abs().max()))/scale
            z = (op.rhs(u+eps*q)-op.rhs(u-eps*q))/(2*eps)
        return (q-.5*dt*z).detach().numpy().reshape(-1)

    def precondition(v):
        q = torch.from_numpy(np.asarray(v)).reshape_as(u)
        return torch.linalg.lu_solve(lu, pivots, q[..., None]).squeeze(-1).numpy().reshape(-1)

    def callback(_):
        nonlocal count
        count += 1

    rhs = -residual.detach().numpy().reshape(-1)
    A = LinearOperator((size, size), matvec=action, dtype=np.float64)
    M = LinearOperator((size, size), matvec=precondition, dtype=np.float64)
    x, info = gmres(A, rhs, M=M, rtol=rtol, atol=1e-13,
                    restart=min(40, size), maxiter=20, callback=callback,
                    callback_type="pr_norm")
    error = float(np.linalg.norm(action(x)-rhs))
    if info != 0 or not np.isfinite(error) or error > max(rtol*np.linalg.norm(rhs), 1e-13):
        raise RuntimeError(f"matrix-free GMRES failed: info={info}, residual={error}")
    return torch.from_numpy(x).reshape_as(u), count, error
