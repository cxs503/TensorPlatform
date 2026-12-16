"""HTTP regression for undefined encounter cutoff; no replacement solver."""
import math

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.domain.ship_seakeeping import router, ResponseRequest
from services.seakeeping import SeakeepingModel, spectrum, uniform_grid, response_statistics


@pytest.mark.parametrize("heading,speed,invalid", [(180., 5., False), (0., 10., True)])
def test_encounter_cutoff_json(heading, speed, invalid):
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    payload = dict(heading_deg=heading, speed_ms=speed, mask_invalid=True)
    req = ResponseRequest(**payload)
    model = SeakeepingModel(**req.hull.model_dump())
    grid = uniform_grid(req.omega_min, req.omega_max, req.n_points)
    spec = spectrum(req.kind, req.Hs, req.Tp, grid, gamma=req.gamma)
    raw = response_statistics(model, spec, heading_deg=heading, speed=speed,
                              mask_invalid=True)
    assert raw["encounter_invalid"] is invalid

    response = TestClient(app).post("/api/v1/calculations/seakeeping_response", json=payload)
    assert response.status_code == 200, response.text
    stats = response.json()["statistics"]
    assert stats["encounter_invalid"] is invalid
    if invalid:
        cutoff = stats["omega_e_first_invalid_rad_s"]
        assert cutoff == raw["omega_e_first_invalid_rad_s"]
        assert abs(cutoff - 9.81 / speed) <= grid[1] - grid[0]
    else:
        assert math.isnan(raw["omega_e_first_invalid_rad_s"])
        assert stats["omega_e_first_invalid_rad_s"] is None
    for key, value in raw.items():
        if key != "omega_e_first_invalid_rad_s":
            assert stats[key] == value
    assert stats["significant_heave"] > 0.0
