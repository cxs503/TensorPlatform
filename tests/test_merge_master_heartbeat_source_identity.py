import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.merge_master.runtime_identity import startup_identity, boundary_policy_identity


@pytest.mark.parametrize('state,expected,reason', [
    ('same', 0, 'fresh_completed_cycle'),
    ('old', 2, 'daemon_package_source_mismatch'),
    ('old_boundary', 2, 'daemon_boundary_policy_mismatch'),
])
def test_execute_health_checks_mounted_source(tmp_path, state, expected, reason):
    manifest = tmp_path / 'manifest.json'
    manifest.write_text('{}')
    digest = startup_identity(SimpleNamespace(execute=True, repos=['TensorPlatform'],
                                             required_check=[]))['startup_package_source_sha256']
    assert digest
    observed = digest if state != 'old' else ('1' if digest[0] != '1' else '2') + digest[1:]
    row = {'pid': 1, 'cycle': 1, 'at': datetime.now(timezone.utc).isoformat(),
           'counts': {}, 'dry_run': False, 'audit_seq': 1, 'audit_head': 'a'*64,
           'startup_identity': {'mode': 'execute', 'configured_repos': ['TensorPlatform'],
                                'startup_package_source_sha256': observed,
                                'startup_workflow_manifest_sha256': hashlib.sha256(manifest.read_bytes()).hexdigest(),
                                'startup_boundary_policy_sha256': ('0'*64 if state == 'old_boundary' else
                                                                   boundary_policy_identity(SimpleNamespace(lexicon="")))}}
    (tmp_path / 'heartbeat.json').write_text(json.dumps(row))
    env = {**os.environ, 'TP_MM_OUTDIR': str(tmp_path), 'TP_MM_ALLOW_EXECUTE': '1',
           'TP_MM_REPOS': 'TensorPlatform', 'TP_MM_WORKFLOW_MANIFEST': str(manifest),
           'TP_MM_HEARTBEAT_MAX_AGE': '900'}
    proc = subprocess.run([sys.executable, '-m', 'tools.merge_master.heartbeat_health'],
                          cwd=Path(__file__).resolve().parents[1], env=env,
                          capture_output=True, text=True)
    assert proc.returncode == expected, proc.stdout + proc.stderr
    assert json.loads(proc.stdout)['reason'] == reason
