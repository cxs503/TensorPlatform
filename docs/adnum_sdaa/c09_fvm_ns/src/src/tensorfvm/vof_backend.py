"""Array and sparse-solver backends for the polyhedral ship VOF integrator."""

import numpy as np
from scipy import sparse
from scipy.sparse import linalg


class CPUBackend:
    name = "cpu"
    xp = np
    sparse = sparse

    @staticmethod
    def host(value):
        return np.asarray(value)

    @staticmethod
    def synchronize():
        pass

    @staticmethod
    def pressure(matrix, rhs, diagonal, guess, rtol):
        try:
            import pyamg
        except ImportError:
            preconditioner = linalg.LinearOperator(matrix.shape, matvec=lambda x: x / diagonal)
        else:
            preconditioner = pyamg.ruge_stuben_solver(matrix, max_coarse=32).aspreconditioner()
        return linalg.cg(
            matrix, rhs, x0=guess, M=preconditioner, rtol=rtol, atol=1e-12, maxiter=1800
        )

    @staticmethod
    def transport(matrix, rhs, guess):
        return linalg.bicgstab(matrix, rhs, x0=guess, rtol=1e-10, atol=1e-12, maxiter=200)


class CUDABackend:
    """FP64 CuPy, Jacobi-preconditioned CG for pressure and CGS for transport."""

    name = "cuda"

    def __init__(self):
        try:
            import cupy
        except ImportError as exc:
            raise RuntimeError(
                "CUDA VOF requires the CuPy CUDA 12 extra and an NVIDIA GPU"
            ) from exc
        self.xp = cupy
        try:
            if cupy.cuda.runtime.getDeviceCount() == 0:
                raise RuntimeError("no visible CUDA devices")
            cupy.zeros(1, dtype=cupy.float64)
            self.synchronize()
        except Exception as exc:
            raise RuntimeError(f"CUDA VOF cannot initialize a GPU: {exc}") from exc

        try:
            from cupyx.scipy import sparse as device_sparse
            from cupyx.scipy.sparse import linalg as device_linalg
        except ImportError as exc:
            raise RuntimeError(f"CUDA sparse runtime libraries could not be loaded: {exc}") from exc
        self.sparse = device_sparse
        self.linalg = device_linalg

    def synchronize(self):
        self.xp.cuda.get_current_stream().synchronize()

    def host(self, value):
        return self.xp.asnumpy(value)

    def _solve(self, solve, matrix, rhs, guess, rtol, maxiter, preconditioner=None):
        # CuPy 13's CG and CGS both enter the recurrence for an exact nonzero
        # initial guess. Check for convergence first to avoid a zero denominator.
        tol = max(1e-12, rtol * float(self.xp.linalg.norm(rhs)))
        if guess is not None and float(self.xp.linalg.norm(rhs - matrix @ guess)) <= tol:
            return guess.copy(), 0
        return solve(matrix, rhs, x0=guess, tol=rtol, atol=1e-12, maxiter=maxiter, M=preconditioner)

    def pressure(self, matrix, rhs, diagonal, guess, rtol):
        inverse = 1 / diagonal
        preconditioner = self.linalg.LinearOperator(
            matrix.shape, matvec=inverse.__mul__, dtype=rhs.dtype
        )
        return self._solve(self.linalg.cg, matrix, rhs, guess, rtol, 1800, preconditioner)

    def transport(self, matrix, rhs, guess):
        return self._solve(self.linalg.cgs, matrix, rhs, guess, 1e-10, 200)


def vof_backend(name):
    if name == "cpu":
        return CPUBackend()
    if name == "cuda":
        return CUDABackend()
    raise ValueError(f"unknown VOF backend {name!r}")
