"""Cross-library conservative mapping primitive (domain-neutral).

Matures the *GAP-CROSS-MAP* document-level gap into a machine-adjudicable
primitive: a reusable operator that transfers a conserved quantity between two
discretisations (e.g. a DEM particle field and a RANS flow field) with three
declared mapping modes and a machine-checkable global-conservation error.

Pipeline implemented here::

    declared mode  ->  conservative operator  ->  epsilon_global  ->  cross-scale study

* :mod:`tools.cross_library_mapping.primitive` —— the three mapping modes
  (``vwa`` / ``flux`` / ``energy``), the ``epsilon_global`` definition
  ``|Q_target - Q_source| / |Q_source|``, the separable box fast path that makes
  a 1:1 → 1:100 cross-scale study affordable, and the machine-checkable study
  report.
* :mod:`tools.cross_library_mapping.verification` —— the six acceptance criteria
  (C1..C6) run as one adjudicable verdict.

The operator is built on :mod:`tools.field_mapper` (exact overlap measures,
declared conservation laws, coverage audit); this package adds the *mode*
vocabulary, the task's ``epsilon_global`` denominator, and the cross-scale
harness.  Nothing here knows what a field means physically and no threshold is
baked in — tolerances arrive from the caller (a benchmark) or from configuration.
"""

from .primitive import (
    CrossLibraryConservativeMap,
    CrossScalePoint,
    CrossScaleStudy,
    MappingMode,
    VerificationReport,
    epsilon_global,
    run_cross_scale_study,
    separable_box_map,
)
from .verification import run_verification

__all__ = [
    "CrossLibraryConservativeMap",
    "CrossScalePoint",
    "CrossScaleStudy",
    "MappingMode",
    "VerificationReport",
    "epsilon_global",
    "run_cross_scale_study",
    "separable_box_map",
    "run_verification",
]
