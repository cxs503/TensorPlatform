"""Failure forensics: terminal-state failure evidence chain for the task pool.

Zero domain semantics: operates only on structural task/execution metadata
(status, result jsonb, budget jsonb, ledger columns). No domain vocabulary
is hardcoded; all labels are execution-stage / root-cause categories.
"""

from .forensics import (  # noqa: F401
    STAGE_VOCAB,
    derive_fail_stage,
    root_cause_label,
    task_spec_defect_flags,
    cluster_failures,
    chi2_contingency,
)

__all__ = [
    "STAGE_VOCAB",
    "derive_fail_stage",
    "root_cause_label",
    "task_spec_defect_flags",
    "cluster_failures",
    "chi2_contingency",
]
