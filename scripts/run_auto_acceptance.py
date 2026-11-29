#!/usr/bin/env python3
"""Continuously review all pending development-task approvals via the v1 API."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT / 'tools/factory')]
from auto_acceptance import POLICY, review_delivery
from services.factory_codex import generate
from services.factory_profile import get_factory_profile


class API:
    def __init__(self):
        self.client = httpx.Client(base_url=os.environ.get('FACTORY_API_URL',
            'http://127.0.0.1:8013/factory-v2/api/v1'), trust_env=False, timeout=30)
        self.logged_at = 0

    def call(self, method, path, **kwargs):
        if time.monotonic() - self.logged_at > 240 or not self.logged_at:
            username = os.getenv('FACTORY_ACCEPTANCE_USER', 'admin')
            accounts = json.loads((ROOT / '.runtime/local-accounts.json').read_text())['accounts']
            r = self.client.post('/auth/login', json={'username': username, 'password': accounts[username]})
            r.raise_for_status()
            self.client.headers['Authorization'] = 'Bearer ' + r.json()['access_token']
            self.logged_at = time.monotonic()
        r = self.client.request(method, path, **kwargs)
        if r.status_code == 401:
            self.logged_at = 0
        r.raise_for_status()
        return r.json()


def run_cycle(api, state_root, receipt_root, infer):
    # Process oldest entries first, limited to the current authenticated tenant.
    pending = api.call('GET', '/tensor/approvals', params={'status': 'pending', 'limit': 200})['items']
    outcomes = []
    for approval in reversed(pending):
        if approval['kind'] != 'dev_acceptance':
            continue
        try:
            mission = api.call('GET', f"/tensor/missions/{approval['mission_id']}")
            if mission['status'] != 'awaiting_acceptance':
                continue
            receipt = review_delivery(mission, approval, state_root, infer)
            receipt['reviewed_at'] = time.time()
            receipt_root.mkdir(parents=True, exist_ok=True, mode=0o700)
            path = receipt_root / f"approval-{approval['id']}.json"
            def submit():
                raw = (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode()
                temporary = path.with_suffix('.tmp')
                temporary.write_bytes(raw)
                temporary.replace(path)
                digest = hashlib.sha256(raw).hexdigest()
                note = (f"自动验收 {POLICY}；由自动服务按用户授权提交，非人类签名。"
                        f"结论：{receipt['decision']}；原因：{receipt['reason'][:1100]}。"
                        f"证据回执：{path.name} SHA256={digest}。仅验收任务交付，不授予合并/发布权限。")
                return api.call('POST', f"/tensor/approvals/{approval['id']}/decide", json={
                    'decision': receipt['decision'], 'note': note,
                    'expected_evidence_sha256': receipt['evidence_sha256'],
                })
            try:
                result = submit()
            except httpx.HTTPStatusError as error:
                if error.response.status_code != 422 or receipt['decision'] != 'approved':
                    raise
                # E.g. an invalid capability-delta declaration cannot be approved.
                # Reject automatically rather than retrying that invalid declaration forever.
                receipt.update(decision='rejected', review_decision='approved',
                               reason='服务端任务验收校验未通过，自动驳回；需修复交付声明。')
                result = submit()
            outcome = {'approval_id': approval['id'], 'mission_id': mission['id'],
                       'status': result['status'], 'mission_status': result['mission_status']}
            outcomes.append(outcome)
            print(json.dumps(outcome), flush=True)
        except Exception as error:
            # No raw provider errors, credentials, report text or prompts in logs.
            # A transport/reviewer outage leaves the task pending for the next cycle.
            print(json.dumps({'approval_id': approval['id'], 'retry': True,
                              'error_class': type(error).__name__}), flush=True)
    return outcomes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    profile = get_factory_profile()
    if profile is None:
        raise RuntimeError('An explicit factory profile is required')
    api = API()
    def infer(prompt, schema):
        return generate(prompt, schema, model=os.getenv('FACTORY_ACCEPTANCE_MODEL', 'qwen3.8-27b'),
                        timeout_seconds=85)
    while True:
        try:
            run_cycle(api, profile.state_root, ROOT / '.runtime/auto-acceptance', infer)
            progression = api.call('POST', '/tensor/factory/objectives/tick')
            if progression['items']:
                print(json.dumps({'objective_progression': progression['items']}, ensure_ascii=False), flush=True)
            archived = api.call('POST', '/tensor/reports/archive-completed')
            if archived['archived']:
                print(json.dumps({'research_reports_archived': archived['archived']}), flush=True)
        except Exception as error:
            print(json.dumps({'retry': True, 'error_class': type(error).__name__}), flush=True)
            if args.once:
                raise
        if args.once:
            return
        time.sleep(10)


if __name__ == '__main__':
    main()
