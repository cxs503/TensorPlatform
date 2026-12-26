"""Completion must persist a tenant-owned report before acknowledging delivery."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import text

from mission_goals import regression_goal

from services.factory_profile import get_factory_profile


def call(f, method, path, ident=1, **kwargs):
    return f['client'].request(method, '/api/v1'+path, headers=f['headers'](ident), **kwargs)


def running(f):
    r = call(f, 'POST', '/tensor/missions', 2, json={
        'goal': regression_goal(
            "Verify and archive the original report before acknowledging completion.",
            test_original_report_is_verified_archived_and_linked_at_completion,
        ),
        'repo': 'factory-project', 'runner': 'native', 'model': 'test-model'})
    assert r.status_code == 200, r.text
    mid = r.json()['id']
    r = call(f, 'POST', '/tensor/missions/claim', 3, json={
        'agent_id': 'report-producer', 'runner': 'native', 'model': 'test-model'})
    token = r.json()['mission']['claim_token']
    assert call(f, 'POST', f'/tensor/missions/{mid}/start', 3,
                json={'claim_token': token}).status_code == 200
    return mid, token


def test_original_report_is_verified_archived_and_linked_at_completion(factory):
    mid, token = running(factory)
    folder = get_factory_profile().state_root / f'm{mid}' / 'artifacts'
    folder.mkdir(parents=True, exist_ok=True)
    raw = ('# 原始研究报告\n\n## 方法\n使用既有配置。\n\n## 结果\n残差尚未达标。\n\n'
           '## 局限\n未做实验精度对照。').encode()
    (folder/'report.md').write_bytes(raw)
    ref = {'name': 'report.md', 'sha256': hashlib.sha256(raw).hexdigest(), 'size_bytes': len(raw)}
    r = call(factory, 'POST', f'/tensor/missions/{mid}/complete', 3, json={
        'claim_token': token, 'status': 'succeeded', 'acceptance': True,
        'summary': {'headline': 'Configuration comparison delivered', 'model': 'test-model',
                    'artifacts': [ref]}, 'checks': {'numerically_converged': False}})
    assert r.status_code == 200, r.text
    rid = r.json()['report_id']
    m = call(factory, 'GET', f'/tensor/missions/{mid}').json()
    assert m['report_id'] == rid and m['report_owed'] is False
    listing = call(factory, 'GET', '/tensor/missions').json()['items'][0]
    assert listing['model'] == 'test-model' and listing['claimed_by'] == 'report-producer'
    assert listing['report_id'] == rid
    report = call(factory, 'GET', f'/tensor/reports/{rid}').json()
    assert raw.decode() in report['markdown']
    assert ref['sha256'] in report['markdown']
    assert report['model'] == 'test-model' and report['worker_id'] == 'report-producer'
    assert report['mission_status'] == 'awaiting_acceptance' and report['artifacts'] == [ref]
    listing = call(factory, 'GET', '/tensor/reports', params={'mission_id': mid}).json()
    assert listing['total'] == 1 and 'markdown' not in listing['items'][0]
    assert call(factory, 'GET', f'/tensor/reports/{rid}', 7).status_code == 404
    assert call(factory, 'GET', '/tensor/reports', 7).json()['total'] == 0
    assert call(factory, 'POST', '/tensor/reports/archive-completed').json()['archived'] == 0


@pytest.mark.parametrize('damage', ['missing', 'tamper', 'symlink'])
def test_unverifiable_original_is_not_presented_as_verified(factory, tmp_path, damage):
    mid, token = running(factory)
    folder = get_factory_profile().state_root / f'm{mid}' / 'artifacts'
    folder.mkdir(parents=True, exist_ok=True)
    p = folder/'report.md'
    if p.exists() or p.is_symlink(): p.unlink()
    raw = b'NEVER CLAIM THIS UNVERIFIED SOURCE AS AUTHENTIC'
    if damage == 'tamper': p.write_bytes(b'changed')
    if damage == 'symlink':
        target = tmp_path/'outside'; target.write_bytes(raw); p.symlink_to(target)
    ref = {'name': 'report.md', 'sha256': hashlib.sha256(raw).hexdigest(), 'size_bytes': len(raw)}
    r = call(factory, 'POST', f'/tensor/missions/{mid}/complete', 3, json={
        'claim_token': token, 'status': 'failed', 'summary': {'artifacts': [ref], 'headline': 'Failed probe'},
        'checks': {'exit_code': 2}})
    assert r.status_code == 200, r.text
    m = call(factory, 'GET', f'/tensor/missions/{mid}').json()
    report = call(factory, 'GET', f"/tensor/reports/{m['report_id']}").json()
    assert '当前不可校验' in report['markdown'] and raw.decode() not in report['markdown']
    assert '"exit_code": 2' in report['markdown'] and report['mission_status'] == 'failed'


def test_foreign_report_cannot_be_linked_and_failed_completion_is_atomic(factory):
    mid, token = running(factory)
    other = call(factory, 'POST', '/tensor/reports', json={
        'title': 'Unrelated standalone report', 'markdown': 'This is unrelated to the completing mission.'})
    assert other.status_code == 200, other.text
    r = call(factory, 'POST', f'/tensor/missions/{mid}/complete', 3, json={
        'claim_token': token, 'status': 'failed', 'report_id': other.json()['id']})
    assert r.status_code == 422
    m = call(factory, 'GET', f'/tensor/missions/{mid}').json()
    assert m['status'] == 'running' and m['report_id'] is None
    assert call(factory, 'GET', '/tensor/reports', params={'mission_id': mid}).json()['total'] == 0


def test_storage_failure_does_not_acknowledge_completion(factory, monkeypatch):
    import services.mission_reports as archive
    mid, token = running(factory)
    def fail(*args, **kwargs): raise RuntimeError('simulated storage outage')
    monkeypatch.setattr(archive, 'archive_mission_report', fail)
    # The endpoint imports the function once; patch that bound reference too.
    monkeypatch.setattr('api.tensor_missions.archive_mission_report', fail)
    with pytest.raises(RuntimeError, match='simulated storage outage'):
        call(factory, 'POST', f'/tensor/missions/{mid}/complete', 3,
             json={'claim_token': token, 'status': 'failed'})
    assert call(factory, 'GET', f'/tensor/missions/{mid}').json()['status'] == 'running'


def test_stop_archives_and_reconciliation_is_idempotent_and_tenant_scoped(factory):
    mid, token = running(factory)
    r = call(factory, 'POST', f'/tensor/missions/{mid}/stop', json={'reason': 'diagnostic stop'})
    assert r.status_code == 200, r.text
    rid = r.json()['report_id']
    assert call(factory, 'GET', f'/tensor/reports/{rid}').json()['mission_status'] == 'stopped'
    # Simulate a historical terminal path predating synchronous archiving.
    with factory['engine'].begin() as db:
        db.execute(text('DELETE FROM tensor_reports WHERE id=:rid'), {'rid': rid})
        db.execute(text('UPDATE tensor_dev_missions SET report_id=NULL,report_owed=TRUE WHERE id=:mid'), {'mid': mid})
    assert call(factory, 'POST', '/tensor/reports/archive-completed', 3).status_code == 403
    assert call(factory, 'POST', '/tensor/reports/archive-completed', 7).json()['archived'] == 0
    def reconcile(_): return call(factory, 'POST', '/tensor/reports/archive-completed').json()['archived']
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(reconcile, range(2))) == 1
    assert call(factory, 'GET', '/tensor/reports', params={'mission_id': mid}).json()['total'] == 1
    assert call(factory, 'POST', '/tensor/reports/archive-completed').json()['archived'] == 0
