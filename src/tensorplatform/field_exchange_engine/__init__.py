"""Cross-solver field-exchange contract and conservative mapping engine.

This package is the *matured* successor of :mod:`tensorplatform.field_exchange_contract`
(m34635).  It adds, on top of the exact-overlap conservative operator already
provided by :mod:`tools.field_mapper`:

* a **FieldExchange JSON schema** (source mesh, target mesh, field name, field
  type, mapping method, conservation constraint) with machine validation;
* a **unified mesh representation** covering structured grids, unstructured
  convex-polygon meshes and particle sets (DEM);
* four **mapping methods** — nearest (baseline, non-conservative),
  volume-weighted (first-order conservative, exact overlap), mortar
  (high-order conservative, P1 reconstruction + exact integration) and RBF
  (radial-basis interpolation, non-conservative by construction);
* **conservation verification** (relative error of the conserved total) and
  **conservation correction** (global scale / bounded residual distribution);
* a **spatial index** (k-d tree for nearest search, bounding-box sweep for
  overlap) and **parallel mapping** (chunked RBF solve).

Nothing in this package knows what a field means physically; tolerances arrive
from the caller (a benchmark) or from the contract.  Domain semantics enter at
the call site only.
"""

from .schema import (
    FIELD_EXCHANGE_SCHEMA,
    MappingMethod,
    ConservationLaw,
    validate_contract,
    ContractError,
)
from .mesh import (
    StructuredMesh,
    UnstructuredMesh,
    ParticleMesh,
    MeshError,
)
from .mapping import (
    MappingOperator,
    NearestOperator,
    VolumeWeightedOperator,
    MortarOperator,
    RBFOperator,
    MappingResult,
    MappingError,
)
from .correction import (
    CorrectionMethod,
    apply_correction,
    CorrectionResult,
)
from .index import KDTreeIndex
from .engine import FieldExchangeEngine, ExchangeResult, EngineError

__all__ = [
    "FIELD_EXCHANGE_SCHEMA",
    "MappingMethod",
    "ConservationLaw",
    "validate_contract",
    "ContractError",
    "StructuredMesh",
    "UnstructuredMesh",
    "ParticleMesh",
    "MeshError",
    "MappingOperator",
    "NearestOperator",
    "VolumeWeightedOperator",
    "MortarOperator",
    "RBFOperator",
    "MappingResult",
    "MappingError",
    "CorrectionMethod",
    "apply_correction",
    "CorrectionResult",
    "KDTreeIndex",
    "FieldExchangeEngine",
    "ExchangeResult",
    "EngineError",
]
