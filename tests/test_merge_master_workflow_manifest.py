"""Required workflow IDs cannot be inferred from the observed successful runs."""
import json

import pytest

from tools.merge_master.workflow_manifest import load_required_workflows, missing_workflows


@pytest.mark.parametrize("raw", ["{}", "[]", '{"A":[]}', '{"A":[true]}',
    '{"A":[0]}', '{"A":[1,1]}', '{"A":["1"]}', '{"A":[1],"A":[2]}'])
def test_invalid_manifest(tmp_path, raw):
    p = tmp_path / "required.json"
    p.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError):
        load_required_workflows(p, ["A"])


def test_repo_coverage(tmp_path):
    p = tmp_path / "required.json"
    p.write_text(json.dumps({"A": [1], "B": [2, 3]}), encoding="utf-8")
    assert load_required_workflows(p, ["A", "B"]) == {"A": (1,), "B": (2, 3)}
    with pytest.raises(ValueError, match="missing required workflow manifest"):
        load_required_workflows(p, ["A", "C"])


def test_missing_required_workflow_on_real_observed_ids():
    # Public TensorPlatform #1504: these are actual GitHub workflow/run IDs.
    observed = [{"id": 50575358279, "workflow_id": 414025406},
                {"id": 50575358290, "workflow_id": 413774292},
                {"id": 50575358341, "workflow_id": 420974145},
                {"id": 50575358320, "workflow_id": 390141183}]
    required = [414025406, 413774292, 420974145, 390141183]
    assert missing_workflows(observed, required) == []
    # Deliberately remove the full-CI record: negative control, not a live snapshot.
    assert missing_workflows(observed[:-1], required) == [390141183]


@pytest.mark.parametrize("run", [{"id": 1}, {"workflow_id": True}, {"workflow_id": "1"}])
def test_invalid_workflow_identity(run):
    with pytest.raises(ValueError):
        missing_workflows([run], [1])
