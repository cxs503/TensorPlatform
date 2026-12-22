"""repro_framework — deterministic reproducibility framework (KPI-REPRO-95 maturation).

Platform mechanism, zero domain semantics: all workload names are synthetic
(e.g. ``synthetic_flux_grid``). The framework provides:

* :mod:`repro_framework.deterministic` — seeded runner with fixed-order
  floating point reduction and deterministic parallel aggregation.
* :mod:`repro_framework.fingerprint` — environment fingerprint collection.
* :mod:`repro_framework.artifacts` — sha256 artifact ledger (experiment_artifacts).
* :mod:`repro_framework.reconcile` — metric caliber reconciliation.
"""

__version__ = "1.0.0"
