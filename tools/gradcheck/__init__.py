"""gradcheck -- shared gradient-verification test package (autodiff S1).

Cross-repo common infrastructure: gradcheck (autograd vs central FD),
step-size convergence table, and the five finite-difference-comparison
trap checks (synthesis.md section 4). Zero domain semantics: fixtures are
synthetic; domain cases are injected via case-spec JSON.
"""

from .core import (GradcheckResult, StepRow, central_fd, gradcheck,
                   rel_err_robust, rel_err_strict, step_convergence)
from .traps import (TrapFinding, run_all_traps, trap1_mechanism,
                    trap2_near_zero, trap3_zero_grad, trap4_fd_floor,
                    trap5_dtype)
from .cases import load_spec, run_case, run_spec_file

__version__ = "0.1.0"

__all__ = [
    "GradcheckResult", "StepRow", "central_fd", "gradcheck",
    "rel_err_robust", "rel_err_strict", "step_convergence",
    "TrapFinding", "run_all_traps", "trap1_mechanism", "trap2_near_zero",
    "trap3_zero_grad", "trap4_fd_floor", "trap5_dtype",
    "load_spec", "run_case", "run_spec_file",
]
