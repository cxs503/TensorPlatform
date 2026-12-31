"""Exercise the real HTTP provider against controlled loopback API responses.
These are negative-control API fixtures, not live GitHub CI results.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest
from tools.merge_master.providers import GitHub

SHA = 'a' * 40


@pytest.mark.parametrize('fault', [None, 'empty', 'wrong_sha', 'missing_sha',
                                  'zero_id', 'negative_id', 'oversize', 'late_failure'])
def test_exact_head_check_identity(fault):
    pages = []

    def row(i):
        return {'id': i, 'head_sha': SHA, 'name': 'test',
                'status': 'completed', 'conclusion': 'success'}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            page = int(parse_qs(urlparse(self.path).query)['page'][0])
            pages.append(page)
            count = 0 if fault == 'empty' else 101
            batch = [] if not count else ([row(i) for i in range(1, 101)]
                                          if page == 1 else [row(101)])
            if page == 1 and fault == 'oversize':
                batch.append(row(101))
            if page == 2:
                if fault == 'wrong_sha':
                    batch[0]['head_sha'] = 'b' * 40
                elif fault == 'missing_sha':
                    del batch[0]['head_sha']
                elif fault in ('zero_id', 'negative_id'):
                    batch[0]['id'] = 0 if fault == 'zero_id' else -1
                elif fault == 'late_failure':
                    batch[0]['conclusion'] = 'failure'
            raw = json.dumps({'total_count': count, 'check_runs': batch}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        gh = GitHub(token='')
        gh.API = f'http://127.0.0.1:{server.server_port}'
        gh.OWNER = 'cxs503'
        result = gh.check_runs('Example', SHA)
        if fault == 'empty':
            assert result == [] and pages == [1]
        elif fault in (None, 'late_failure'):
            assert len(result) == 101 and pages == [1, 2]
            assert result[-1]['conclusion'] == ('failure' if fault else 'success')
        else:
            assert len(result) == 1 and result[0]['error'] == 'invalid_check_runs'
            assert result[0]['head_sha'] == SHA and result[0]['conclusion'] == 'failure'
            assert pages == ([1] if fault == 'oversize' else [1, 2])
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
