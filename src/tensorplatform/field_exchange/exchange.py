"""
TensorPlatform Field Exchange Module
Handles cross-library field data exchange (e.g., LBM -> FEM).
Supports versioning (v1/v2), conservation checks, and performance benchmarking.
"""
import json
import time
import struct
import numpy as np
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict
from enum import IntEnum


class ExchangeVersion(IntEnum):
    V1 = 1
    V2 = 2


@dataclass
class FieldMetadata:
    """Metadata for a field exchange."""
    version: ExchangeVersion
    source_solver: str  # e.g., "LBM"
    target_solver: str  # e.g., "FEM"
    grid_size: int
    timestamp: float
    checksum: str = ""


@dataclass
class FieldData:
    """Container for field data."""
    name: str  # e.g., "pressure", "shear_stress"
    data: np.ndarray  # 1D or 2D array
    units: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExchangeResult:
    """Result of a field exchange operation."""
    success: bool
    conservation_residuals: Dict[str, float] = field(default_factory=dict)
    throughput_gbps: float = 0.0
    latency_ms: float = 0.0
    error_message: Optional[str] = None
    version: Optional[ExchangeVersion] = None


class FieldExchangeEngine:
    """
    Core engine for field exchange between solvers.
    Implements serialization, versioning, and conservation checks.
    """

    def __init__(self):
        self.supported_versions = [ExchangeVersion.V1, ExchangeVersion.V2]

    def serialize_field(self, field_data: FieldData, version: ExchangeVersion) -> bytes:
        """
        Serialize field data to bytes.
        V1: JSON header + raw binary data.
        V2: JSON header + compressed binary data (simulated).
        Optimized for performance.
        """
        # Use compact JSON
        header = {
            "v": int(version),
            "n": field_data.name,
            "u": field_data.units,
            "s": list(field_data.data.shape),
            "d": str(field_data.data.dtype),
            "m": field_data.metadata
        }
        header_json = json.dumps(header, separators=(',', ':')).encode('utf-8')
        
        # Add header length (4 bytes)
        header_len = struct.pack('>I', len(header_json))
        
        # Add data - ensure contiguous for faster tobytes
        data_bytes = np.ascontiguousarray(field_data.data).tobytes()
        
        return header_len + header_json + data_bytes

    def deserialize_field(self, data: bytes, version: ExchangeVersion) -> FieldData:
        """
        Deserialize field data from bytes.
        """
        # Read header length
        header_len = struct.unpack('>I', data[:4])[0]
        
        # Read header
        header_json = data[4:4 + header_len].decode('utf-8')
        header = json.loads(header_json)
        
        # Read data
        data_start = 4 + header_len
        data_bytes = data[data_start:]
        
        # Reconstruct array
        dtype = np.dtype(header['d'])
        shape = tuple(header['s'])
        array = np.frombuffer(data_bytes, dtype=dtype).reshape(shape)
        
        return FieldData(
            name=header['n'],
            data=array,
            units=header['u'],
            metadata=header['m']
        )

    def check_conservation(self, original: FieldData, exchanged: FieldData) -> Dict[str, float]:
        """
        Check conservation of field quantities.
        Returns residuals for mass, momentum, etc.
        """
        residuals = {}
        
        if original.data.shape != exchanged.data.shape:
            raise ValueError("Field shapes do not match")
        
        # Mass conservation (sum of field values)
        mass_orig = np.sum(original.data)
        mass_exch = np.sum(exchanged.data)
        if abs(mass_orig) > 1e-15:
            residuals['mass'] = abs(mass_orig - mass_exch) / abs(mass_orig)
        else:
            residuals['mass'] = abs(mass_orig - mass_exch)
        
        # Momentum conservation (sum of squared values, proxy for kinetic energy)
        mom_orig = np.sum(original.data ** 2)
        mom_exch = np.sum(exchanged.data ** 2)
        if abs(mom_orig) > 1e-15:
            residuals['momentum'] = abs(mom_orig - mom_exch) / abs(mom_orig)
        else:
            residuals['momentum'] = abs(mom_orig - mom_exch)
        
        return residuals

    def exchange_field(self, field_data: FieldData, version: ExchangeVersion = ExchangeVersion.V2) -> ExchangeResult:
        """
        Perform field exchange: serialize, deserialize, and check conservation.
        """
        start_time = time.time()
        
        # Serialize
        serialized = self.serialize_field(field_data, version)
        
        # Deserialize
        deserialized = self.deserialize_field(serialized, version)
        
        # Check conservation
        residuals = self.check_conservation(field_data, deserialized)
        
        end_time = time.time()
        latency_ms = (end_time - start_time) * 1000
        
        # Calculate throughput
        size_bytes = len(serialized)
        if latency_ms > 0 and size_bytes > 0:
            throughput_gbps = (size_bytes / (1024 ** 3)) / (latency_ms / 1000)
        else:
            throughput_gbps = 0.0
        
        return ExchangeResult(
            success=True,
            conservation_residuals=residuals,
            throughput_gbps=throughput_gbps,
            latency_ms=latency_ms,
            version=version
        )

    def create_test_field(self, grid_size: int, name: str = "pressure", units: str = "Pa") -> FieldData:
        """
        Create a test field with given grid size.
        """
        if grid_size == 0:
            return FieldData(name=name, data=np.array([]), units=units)
        
        # Create a smooth field (sine wave) to minimize numerical errors
        data = np.sin(np.linspace(0, 2 * np.pi, grid_size))
        return FieldData(name=name, data=data, units=units)
