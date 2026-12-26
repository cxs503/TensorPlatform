"""Real SQLAlchemy/SQLite scans and strict JSON response rendering."""
import json

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from services.reference_uq_retrospective import (
    count_unachievable_by_verdict,
    scan_reports_for_unachievable,
)


@pytest.mark.parametrize("threshold,u_ref,want_threshold,want_u_ref", [
    (float("nan"), 0.1, None, 0.1),
    (1.0, float("inf"), 1.0, None),
    (float("-inf"), 0.1, None, 0.1),
    (10**400, 0.1, None, 0.1),
    (True, 0.1, None, 0.1),
    (1.0, "bad", 1.0, None),
    (-1.0, 0.1, -1.0, 0.1),
    (1.0, None, 1.0, None),
])
def test_invalid_report_gap_is_json_safe(threshold, u_ref, want_threshold, want_u_ref):
    raw = json.dumps({"criterion_name": "bad", "threshold": threshold, "u_ref": u_ref})
    valid = json.dumps({"criterion_name": "valid", "threshold": 1.0, "u_ref": 0.6})
    passed = json.dumps({"criterion_name": "pass", "threshold": 1.0, "u_ref": 0.1})
    engine = create_engine("sqlite:///:memory:")
    with Session(engine) as db:
        db.execute(text("CREATE TABLE tensor_reports (id INTEGER PRIMARY KEY, title TEXT, markdown TEXT, mission_id INTEGER, created_at INTEGER)"))
        for n, markdown in enumerate((raw, valid, passed), 1):
            db.execute(text("INSERT INTO tensor_reports VALUES (:id, 'fixture', :md, NULL, :id)"), {"id": n, "md": markdown})
        db.commit()
        rows = scan_reports_for_unachievable(db)
        # Starlette uses allow_nan=False, as at the HTTP response boundary.
        decoded = json.loads(JSONResponse(rows).body)
        by_name = {item["criterion_name"]: item for item in decoded}
        assert set(by_name) == {"bad", "valid"}
        bad = by_name["bad"]
        assert bad["verdict"] == "GAP"
        assert bad["report_id"] == 1
        assert bad["threshold"] == want_threshold
        assert bad["u_ref"] == want_u_ref
        assert by_name["valid"]["verdict"] == "UNACHIEVABLE"
        assert by_name["valid"]["threshold"] == 1.0
        assert by_name["valid"]["u_ref"] == 0.6
        assert count_unachievable_by_verdict(db) == {"GAP": 1, "UNACHIEVABLE": 1}
        assert db.execute(text("SELECT markdown FROM tensor_reports WHERE id=1")).scalar_one() == raw
    engine.dispose()
