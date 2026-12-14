"""Workaround for a torch 2.7.1 defect that breaks torch.func.jvp.

torch 2.7.1's ``torch.jit.script`` can return a plain Python function (instead of a
ScriptFunction) for some ops, so ``torch._decomp.decompositions_for_jvp`` fails at
import time with ``AttributeError: 'function' object has no attribute 'graph'`` when
registering the nll_loss_backward jvp decomposition.  Any ``jvp`` call then dies.

This shim wraps ``torch.jit.script`` so that a non-scriptable result is given a dummy
graph.  The dummy graph is only ever registered for ops we never call (nll_loss_*), so
it is harmless for LBM workloads.  The source code under test is NOT modified.
"""
import torch

_applied = False


def apply():
    global _applied
    if _applied:
        return
    _applied = True
    try:
        _dummy_graph = torch.jit.CompilationUnit('def f():\n    pass\n').f.graph
    except Exception:  # noqa: BLE001
        return
    _orig = torch.jit.script

    def _safe(fn, *a, **k):
        r = _orig(fn, *a, **k)
        if not hasattr(r, 'graph'):
            class _W:  # noqa: D401
                pass
            w = _W()
            w.graph = _dummy_graph
            return w
        return r

    torch.jit.script = _safe


apply()
