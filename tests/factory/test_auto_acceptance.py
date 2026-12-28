"""Automatic review must reject bad evidence and preserve API authorization."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest
from sqlalchemy import text

from mission_goals import regression_goal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/factory'))
from auto_acceptance import review_delivery
from services.mission_acceptance import approval_evidence_sha256

spec = importlib.util.spec_from_file_location('auto_acceptance_runner', ROOT / 'scripts/run_auto_acceptance.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class API:
    def __init__(self, factory):
        self.factory = factory

    def call(self, method, path, **kwargs):
        r = self.factory['client'].request(method, '/api/v1' + path,
            headers=self.factory['headers'](1), **kwargs)
        r.raise_for_status()
        return r.json()


def approve(prompt, schema):
    return {'model': 'separate-review-model', 'data': {
        'decision': 'approved', 'reason': 'Static-review delivery matches the goal.',
        'limitations': ['No production or domain validation.']}, 'usage': {}}


def delivery(factory, tmp_path, *, criteria=None, summary_extra=None):
    c = factory['client']; h = factory['headers']
    goal = regression_goal(
        "Deliver a bounded static-review report and check rejection of damaged evidence.",
        test_bad_evidence_is_rejected_without_model_review,
    )
    body = {'goal': goal,
            'repo': 'factory-project', 'runner': 'native', 'task_key': 'auto-review-test'}
    if criteria:
        body['acceptance_criteria'] = criteria
    r = c.post('/api/v1/tensor/missions', headers=h(2), json=body)
    assert r.status_code == 200, r.text
    mid = r.json()['id']
    r = c.post('/api/v1/tensor/missions/claim', headers=h(3),
               json={'agent_id': 'producer', 'runner': 'native'})
    assert r.status_code == 200, r.text
    token = r.json()['mission']['claim_token']
    r = c.post(f'/api/v1/tensor/missions/{mid}/start', headers=h(3), json={'claim_token': token})
    assert r.status_code == 200, r.text
    state = tmp_path / 'agent'; folder = state / f'm{mid}' / 'artifacts'
    folder.mkdir(parents=True)
    data = {'scope': 'source-review-only', 'usage': {'input_tokens': 12},
            'report': {'summary': 'Static review only; no code changes or production claims.'}}
    (folder / 'result.json').write_text(json.dumps(data))
    (folder / 'report.md').write_text('Static review with bounded evidence and explicit limitations.')
    def ref(name):
        raw = (folder / name).read_bytes()
        return {'name': name, 'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    claims = {'claims': [{'artifact': ref('result.json'), 'pointer': '/usage/input_tokens',
                         'expected': 12, 'unit': 'tokens'}], 'figures': []}
    (folder / 'evidence-claims.json').write_text(json.dumps(claims))
    refs = [ref(p.name) for p in sorted(folder.iterdir())]
    summary = {'headline': 'Static review delivered', 'scope': 'source-review-only',
               'artifacts': refs, 'quality_gate': {'passed': True}}
    summary.update(summary_extra or {})
    r = c.post(f'/api/v1/tensor/missions/{mid}/complete', headers=h(3), json={
        'claim_token': token, 'status': 'succeeded', 'acceptance': True,
        'summary': summary, 'checks': {'scope': 'source-review-only'}})
    assert r.status_code == 200, r.text
    api = API(factory)
    mission = api.call('GET', f'/tensor/missions/{mid}')
    approval = api.call('GET', '/tensor/approvals')['items'][0]
    return api, state, folder, mission, approval


def test_service_accepts_pending_delivery_and_closes_audit(factory, tmp_path):
    api, state, folder, mission, approval = delivery(factory, tmp_path)
    assert mission['task_key'] == 'auto-review-test'
    outcomes = runner.run_cycle(api, state, tmp_path / 'receipts', approve)
    assert outcomes == [{'approval_id': approval['id'], 'mission_id': mission['id'],
                         'status': 'approved', 'mission_status': 'succeeded'}]
    detail = api.call('GET', f"/tensor/missions/{mission['id']}")
    assert detail['status'] == 'succeeded' and detail['result']['accepted']
    audit = api.call('GET', f"/tensor/sessions/{mission['session_id']}")
    assert audit['status'] == 'completed'
    assert audit['events'][-1]['kind'] == 'approval_decided'
    assert '自动验收' in detail['approval']['decision_note']
    assert runner.run_cycle(api, state, tmp_path / 'receipts', approve) == []


@pytest.mark.parametrize('damage', ['tamper', 'missing', 'traversal', 'symlink', 'false_gate', 'claim_tamper'])
def test_bad_evidence_is_rejected_without_model_review(factory, tmp_path, damage):
    api, state, folder, mission, approval = delivery(factory, tmp_path)
    if damage == 'tamper':
        (folder / 'report.md').write_text('tampered')
    elif damage == 'missing':
        (folder / 'result.json').unlink()
    elif damage == 'traversal':
        approval['evidence']['summary']['artifacts'][0]['name'] = '../outside'
    elif damage == 'symlink':
        content = (folder / 'report.md').read_bytes()
        outside = tmp_path / 'outside'; outside.write_bytes(content)
        (folder / 'report.md').unlink(); (folder / 'report.md').symlink_to(outside)
    elif damage == 'false_gate':
        approval['evidence']['summary']['quality_gate']['passed'] = False
    else:
        payload = json.loads((folder / 'evidence-claims.json').read_text())
        payload['claims'][0]['expected'] = 999
        raw = json.dumps(payload).encode(); (folder / 'evidence-claims.json').write_bytes(raw)
        ref = next(r for r in approval['evidence']['summary']['artifacts'] if r['name'] == 'evidence-claims.json')
        ref.update(size_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    mission['result']['evidence'] = approval['evidence']
    def forbidden(*args):
        pytest.fail('invalid evidence must not reach the model')
    result = review_delivery(mission, approval, state, forbidden)
    assert result['decision'] == 'rejected'


def test_model_can_reject_goal_mismatch_and_service_records_failure(factory, tmp_path):
    api, state, folder, mission, approval = delivery(factory, tmp_path)
    def reject(*args):
        return {'model': 'reviewer', 'data': {'decision': 'rejected',
            'reason': 'Goal requires evidence absent from the report.', 'limitations': []}}
    outcome = runner.run_cycle(api, state, tmp_path / 'receipts', reject)
    assert outcome[0]['mission_status'] == 'failed'
    assert api.call('GET', f"/tensor/missions/{mission['id']}")['approval']['status'] == 'rejected'


def test_reviewer_outage_keeps_task_pending_for_retry(factory, tmp_path):
    api, state, folder, mission, approval = delivery(factory, tmp_path)
    def unavailable(*args):
        raise TimeoutError('provider unavailable')
    assert runner.run_cycle(api, state, tmp_path / 'receipts', unavailable) == []
    assert api.call('GET', f"/tensor/missions/{mission['id']}")['status'] == 'awaiting_acceptance'
    assert runner.run_cycle(api, state, tmp_path / 'receipts', approve)[0]['status'] == 'approved'


def test_invalid_capability_declaration_is_automatically_rejected(factory, tmp_path):
    api, state, folder, mission, approval = delivery(factory, tmp_path,
        summary_extra={'capability_delta': {'category': 'invalid-category'}})
    outcome = runner.run_cycle(api, state, tmp_path / 'receipts', approve)
    assert outcome[0]['status'] == 'rejected'
    assert api.call('GET', f"/tensor/missions/{mission['id']}")['status'] == 'failed'


def test_stale_evidence_and_unauthorized_principals_cannot_decide(factory, tmp_path):
    api, state, folder, mission, approval = delivery(factory, tmp_path)
    digest = approval_evidence_sha256(approval['evidence'])
    endpoint = f"/api/v1/tensor/approvals/{approval['id']}/decide"
    body = {'decision': 'approved', 'expected_evidence_sha256': digest}
    for ident in [2, 3, 5]:
        assert factory['client'].post(endpoint, headers=factory['headers'](ident), json=body).status_code == 403
    assert factory['client'].post(endpoint, headers=factory['headers'](7), json=body).status_code == 404
    with factory['engine'].begin() as db:
        db.execute(text("UPDATE tensor_approval_requests SET evidence=evidence || CAST(:patch AS jsonb) WHERE id=:id"),
                   {'id': approval['id'], 'patch': json.dumps({'revision': 2})})
    r = factory['client'].post(endpoint, headers=factory['headers'](1), json=body)
    assert r.status_code == 409
    assert api.call('GET', f"/tensor/missions/{mission['id']}")['status'] == 'awaiting_acceptance'


def test_frozen_criteria_drift_is_rejected(factory, tmp_path):
    api, state, folder, mission, approval = delivery(factory, tmp_path,
        criteria=[{'statement': 'A specific static review must be delivered.'}])
    mission['acceptance_criteria'][0]['statement'] = 'A different requirement'
    approval['evidence']['acceptance_criteria'] = mission['acceptance_criteria']
    mission['result']['evidence'] = approval['evidence']
    result = review_delivery(mission, approval, state, approve)
    assert result['decision'] == 'rejected'
    assert result['checks'][-1]['name'] == 'frozen criteria fingerprint'


def test_cycle_processes_all_development_tasks_and_skips_other_approval_kinds(tmp_path):
    class Pending:
        def call(self, method, path, **kwargs):
            if path == '/tensor/approvals':
                return {'items': [{'id': 3, 'mission_id': 3, 'kind': 'stage_promotion'},
                    {'id': 2, 'mission_id': 2, 'kind': 'dev_acceptance', 'status': 'pending', 'evidence': {}},
                    {'id': 1, 'mission_id': 1, 'kind': 'dev_acceptance', 'status': 'pending', 'evidence': {}}]}
            if method == 'GET':
                return {'id': int(path.split('/')[-1]), 'status': 'awaiting_acceptance'}
            return {'status': 'rejected', 'mission_status': 'failed'}
    outcomes = runner.run_cycle(Pending(), tmp_path, tmp_path / 'receipts', approve)
    assert [o['mission_id'] for o in outcomes] == [1, 2]

@pytest.mark.parametrize("with_digest", [True, False])
@pytest.mark.parametrize("replacement", [{"revision": 2}, None, [], "invalid"])
def test_approval_rechecks_locked_mission_evidence(factory, tmp_path, replacement, with_digest):
    api, state, folder, mission, approval = delivery(factory, tmp_path)
    digest = approval_evidence_sha256(approval["evidence"])
    endpoint = f"/api/v1/tensor/approvals/{approval['id']}/decide"
    body = {"decision": "approved"}
    if with_digest:
        body["expected_evidence_sha256"] = digest
    # Change only the live mission, not the immutable approval snapshot.
    with factory["engine"].begin() as db:
        db.execute(text("UPDATE tensor_dev_missions SET result=result || CAST(:patch AS jsonb) WHERE id=:id"),
                   {"id": mission["id"], "patch": json.dumps({"evidence": replacement})})
    response = factory["client"].post(endpoint, headers=factory["headers"](1), json=body)
    assert response.status_code == 409, response.text
    detail = api.call("GET", f"/tensor/missions/{mission['id']}")
    assert detail["status"] == "awaiting_acceptance"
    assert detail["approval"]["status"] == "pending"
    # Restore the exact reviewed snapshot: the legitimate approval can proceed.
    with factory["engine"].begin() as db:
        db.execute(text("UPDATE tensor_dev_missions SET result=result || CAST(:patch AS jsonb) WHERE id=:id"),
                   {"id": mission["id"], "patch": json.dumps({"evidence": approval["evidence"]})})
    response = factory["client"].post(endpoint, headers=factory["headers"](1), json=body)
    assert response.status_code == 200, response.text
    assert response.json()["mission_status"] == "succeeded"
