"""
TensorPlatform Field Exchange API
FastAPI endpoints for field exchange operations.
"""
from fastapi import FastAPI, HTTPException, Query
from typing import Dict, Any, Optional
import numpy as np
import json
from ..field_exchange.exchange import FieldExchangeEngine, FieldData, ExchangeVersion, ExchangeResult

app = FastAPI(title="TensorPlatform Field Exchange API")
engine = FieldExchangeEngine()


@app.post("/api/v1/field/exchange")
async def exchange_field(
    field_name: str = Query(..., description="Name of the field"),
    units: str = Query("Pa", description="Units of the field"),
    grid_size: int = Query(1000, description="Grid size"),
    version: int = Query(2, description="Exchange version (1 or 2)"),
    data: Optional[str] = Query(None, description="Base64 encoded field data (optional)")
):
    """
    Perform field exchange between solvers.
    """
    try:
        version_enum = ExchangeVersion(version)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid version: {version}. Must be 1 or 2.")
    
    if grid_size < 0:
        raise HTTPException(status_code=422, detail="Grid size must be non-negative.")
    
    # Create test field
    field_data = engine.create_test_field(grid_size, field_name, units)
    
    # Perform exchange
    result = engine.exchange_field(field_data, version_enum)
    
    return {
        "success": result.success,
        "conservation_residuals": result.conservation_residuals,
        "throughput_gbps": result.throughput_gbps,
        "latency_ms": result.latency_ms,
        "version": int(result.version)
    }


@app.post("/api/v1/field/benchmark")
async def benchmark_exchange(
    grid_sizes: str = Query("1000,10000,100000", description="Comma-separated grid sizes"),
    version: int = Query(2, description="Exchange version (1 or 2)")
):
    """
    Benchmark field exchange performance.
    """
    try:
        version_enum = ExchangeVersion(version)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid version: {version}. Must be 1 or 2.")
    
    sizes = [int(s.strip()) for s in grid_sizes.split(",")]
    results = []
    
    for size in sizes:
        field_data = engine.create_test_field(size, "pressure", "Pa")
        result = engine.exchange_field(field_data, version_enum)
        results.append({
            "grid_size": size,
            "throughput_gbps": result.throughput_gbps,
            "latency_ms": result.latency_ms,
            "mass_residual": result.conservation_residuals.get('mass', 0.0),
            "momentum_residual": result.conservation_residuals.get('momentum', 0.0)
        })
    
    return {"results": results}
