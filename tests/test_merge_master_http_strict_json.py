"""Controlled HTTP response fixtures; not live GitHub CI or acceptance."""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tools.merge_master.providers import Http


@pytest.mark.parametrize('payload, expected, raw', [
    (b'{"conclusion":"failure","conclusion":"success"}', None, False),
    (b'{"repository":{"full_name":"other/repo","full_name":"cxs503/repo"}}', None, False),
    (b'[{"state":"failed","state":"success"}]', None, False),
    (b'{"value":NaN}', None, False),
    (b'{"value":Infinity}', None, False),
    (b'{"value":-Infinity}', None, False),
    (b'{"value":1e999}', None, False),
    (b'{"conclusion":"success"}', {'conclusion':'success'}, False),
    (b'[{"id":1}]', [{'id':1}], False),
    (b'[]', [], False),
    (b'{"value":1.25}', {'value':1.25}, False),
    (b'{"x":1,"x":2}', '{"x":1,"x":2}', True),
])
def test_http_response_strict_json(payload, expected, raw):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        response = Http().request(f'http://127.0.0.1:{server.server_port}/', raw=raw)
        if expected is None:
            assert response['status'] == 0
            assert 'json' not in response
        else:
            assert response['status'] == 200
            assert response['text' if raw else 'json'] == expected
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
