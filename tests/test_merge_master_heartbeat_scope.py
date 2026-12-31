import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

@pytest.mark.parametrize('configured,observed,healthy', [
    ('TensorPlatform TensorFVM', ['TensorPlatform'], False),
    ('TensorPlatform', ['TensorPlatform', 'TensorFVM'], False),
    ('TensorPlatform TensorFVM', ['TensorFVM', 'TensorPlatform'], True),
    ('TensorPlatform', ['TensorPlatform'], True),
    ('TensorPlatform', ['TensorPlatform','TensorPlatform'], False),
    ('TensorPlatform', None, False),
    ('TensorPlatform TensorPlatform', ['TensorPlatform'], False),
    ('', ['TensorPlatform'], False),
    ('TensorPlatform\nTensorFVM', ['TensorPlatform','TensorFVM'], False),
    ('TensorPlatform\u00a0TensorFVM', ['TensorPlatform','TensorFVM'], False),
    ('--execute', ['--execute'], False),
])
def test_scope(tmp_path, configured, observed, healthy):
    identity = {'mode': 'plan'}
    if observed is not None:
        identity['configured_repos'] = observed
    row = {'pid': 1, 'cycle': 1, 'at': datetime.now(timezone.utc).isoformat(),
           'counts': {}, 'dry_run': True, 'audit_seq': 1, 'audit_head': 'a'*64,
           'startup_identity': identity}
    (tmp_path / 'heartbeat.json').write_text(json.dumps(row))
    env = {**os.environ, 'TP_MM_OUTDIR': str(tmp_path), 'TP_MM_ALLOW_EXECUTE': '0',
           'TP_MM_REPOS': configured, 'TP_MM_HEARTBEAT_MAX_AGE': '900'}
    proc = subprocess.run([sys.executable,'-m','tools.merge_master.heartbeat_health'],
                          env=env, cwd=Path(__file__).resolve().parents[1],
                          capture_output=True,text=True)
    assert proc.returncode == (0 if healthy else 2), proc.stdout + proc.stderr
    assert json.loads(proc.stdout)['ok'] is healthy
