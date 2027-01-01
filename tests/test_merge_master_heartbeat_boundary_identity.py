import hashlib
import json
from datetime import datetime, timezone

import pytest

from tools.merge_master.heartbeat_health import heartbeat_health
from tools.merge_master.runtime_identity import _boundary_policy_digest


@pytest.mark.parametrize('change', ['none', 'scanner', 'lexicon'])
def test_health_boundary_identity(tmp_path, change):
    scanner = tmp_path / 'scanner.py'
    scanner.write_text('# reviewed scanner\n')
    lexicon = tmp_path / 'lexicon.json'
    lexicon.write_text('{}')

    def digest():
        return _boundary_policy_digest(scanner, hashlib.sha256(lexicon.read_bytes()).hexdigest())

    original = digest()
    row = {'pid': 1, 'cycle': 1, 'at': datetime.now(timezone.utc).isoformat(),
           'counts': {}, 'dry_run': False, 'audit_seq': 1, 'audit_head': 'a'*64,
           'startup_identity': {'mode': 'execute', 'configured_repos': ['TensorPlatform'],
                                'startup_package_source_sha256': 'b'*64,
                                'startup_workflow_manifest_sha256': 'c'*64,
                                'startup_boundary_policy_sha256': original}}
    path = tmp_path / 'heartbeat.json'
    path.write_text(json.dumps(row))
    if change == 'scanner':
        scanner.write_text('# changed scanner\n')
    elif change == 'lexicon':
        lexicon.write_text('{"changed": true}')
    result = heartbeat_health(path, expected_mode='execute', max_age=900,
                              expected_boundary_policy_sha256=digest())
    assert result['ok'] is (change == 'none')
    assert result['reason'] == ('fresh_completed_cycle' if change == 'none'
                                else 'daemon_boundary_policy_mismatch')
