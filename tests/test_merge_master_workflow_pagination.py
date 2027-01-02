"""Workflow pagination regression over a real loopback HTTP connection.

Controlled API responses exercise pagination; they are not live GitHub CI.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest
from tools.merge_master.providers import GitHub

SHA = 'a' * 40


@pytest.mark.parametrize('fault,expected', [
    (None, None),
    ('case_alias', None),
    ('wrong_owner', 'invalid_workflow_repository'),
    ('wrong_repo', 'invalid_workflow_repository'),
    ('missing_repository', 'invalid_workflow_repository'),
    ('malformed_repository', 'invalid_workflow_repository'),
    ('missing_name', 'invalid_workflow_repository'),
    ('late_failure', 'workflow_not_successful:101:status=completed:conclusion=failure'),
    ('late_pending', 'workflow_not_successful:101:status=queued:conclusion=none'),
    ('missing_required', 'missing_required_workflows:2'),
    ('duplicate', 'invalid_workflow_identity'),
    ('wrong_sha', 'invalid_workflow_identity'),
    ('zero_id', 'invalid_workflow_identity'),
    ('changed_count', 'workflow_runs_changed_during_pagination'),
    ('http_503', 'workflow_runs_unavailable'),
    ('short_page', 'missing_or_incomplete_workflow_runs'),
    ('cap', 'missing_or_incomplete_workflow_runs'),
])
def test_workflow_pages(fault, expected):
    requests = []
    def run(i):
        return {'id': i, 'workflow_id': 1 if i < 101 else 2,
                'head_sha': SHA, 'event': 'pull_request',
                'repository': {'full_name': 'cxs503/Example'},
                'status': 'completed', 'conclusion': 'success'}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            query = parse_qs(urlparse(self.path).query)
            page = int(query.get('page', ['1'])[0])
            requests.append(page)
            count = 1000 if fault == 'cap' else 101
            status = 200
            if page == 1:
                batch = [run(i) for i in range(1, 101)]
            else:
                batch = [run(101)]
                if fault == 'case_alias':
                    batch[0]['repository']['full_name'] = 'CXS503/example'
                if fault == 'wrong_owner':
                    batch[0]['repository']['full_name'] = 'other/Example'
                if fault == 'wrong_repo':
                    batch[0]['repository']['full_name'] = 'cxs503/Other'
                if fault == 'missing_repository':
                    del batch[0]['repository']
                if fault == 'malformed_repository':
                    batch[0]['repository'] = 'cxs503/Example'
                if fault == 'missing_name':
                    batch[0]['repository'] = {}
                if fault == 'late_failure':
                    batch[0]['conclusion'] = 'failure'
                if fault == 'late_pending':
                    batch[0].update(status='queued', conclusion=None)
                if fault == 'missing_required':
                    batch[0]['workflow_id'] = 1
                if fault == 'duplicate':
                    batch[0]['id'] = 1
                if fault == 'wrong_sha':
                    batch[0]['head_sha'] = 'b' * 40
                if fault == 'zero_id':
                    batch[0]['id'] = 0
                if fault == 'changed_count':
                    count = 102
                if fault == 'http_503':
                    status = 503
                if fault == 'short_page':
                    batch = []
            raw = json.dumps({'total_count': count, 'workflow_runs': batch}).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        gh = GitHub(token='')
        gh.API = 'http://127.0.0.1:%d' % server.server_port
        gh.OWNER = 'cxs503'
        blockers = gh.pr_workflow_blockers('Example', SHA, (1, 2))
        assert [item['error'] for item in blockers] == ([] if expected is None else [expected])
        assert requests == ([1] if fault == 'cap' else [1, 2])
        assert all(item['head_sha'] == SHA and item['conclusion'] == 'failure' for item in blockers)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
