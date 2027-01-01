import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

from tools.merge_master.runtime_identity import startup_identity, boundary_policy_identity

import pytest


@pytest.mark.parametrize('state,healthy', [
    ('same', True), ('changed', False), ('missing', False),
    ('unset', False), ('directory', False), ('plan', True),
])
def test_live_manifest_identity(tmp_path, state, healthy):
    manifest = tmp_path / 'required workflows.json'
    original = b'{"TensorPlatform":{"workflow_ids":[390141183],"required_checks":["backend suite"]}}'
    manifest.write_bytes(original)
    mode = 'plan' if state == 'plan' else 'execute'
    row = {'pid': 1, 'cycle': 1, 'at': datetime.now(timezone.utc).isoformat(),
           'counts': {}, 'dry_run': mode == 'plan', 'audit_seq': 1,
           'audit_head': 'a'*64, 'startup_identity': {
               'mode': mode, 'configured_repos': ['TensorPlatform'],
               'startup_package_source_sha256': startup_identity(SimpleNamespace(
                   execute=True, repos=['TensorPlatform'], required_check=[]
               ))['startup_package_source_sha256'],
               'startup_boundary_policy_sha256': boundary_policy_identity(SimpleNamespace(lexicon="")),
               'startup_workflow_manifest_sha256': hashlib.sha256(original).hexdigest()}}
    (tmp_path / 'heartbeat.json').write_text(json.dumps(row))
    if state == 'changed':
        manifest.write_bytes(original.replace(b'390141183', b'420974145'))
    elif state == 'missing':
        manifest.unlink()
    elif state == 'directory':
        manifest.unlink()
        manifest.mkdir()
    env = {**os.environ, 'TP_MM_OUTDIR': str(tmp_path),
           'TP_MM_ALLOW_EXECUTE': '0' if mode == 'plan' else '1',
           'TP_MM_REPOS': 'TensorPlatform', 'TP_MM_HEARTBEAT_MAX_AGE': '900',
           'TP_MM_WORKFLOW_MANIFEST': '' if state in ('unset', 'plan') else str(manifest)}
    result = subprocess.run([sys.executable, '-m', 'tools.merge_master.heartbeat_health'],
                            cwd=Path(__file__).resolve().parents[1], env=env,
                            capture_output=True, text=True)
    assert result.returncode == (0 if healthy else 2), result.stdout + result.stderr
    assert json.loads(result.stdout)['ok'] is healthy
