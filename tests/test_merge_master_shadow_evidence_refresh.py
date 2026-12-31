"""Offline replay of shadow observations, not GitHub or merge authorization tests."""
import ast
import pathlib
import re

import pytest

SOURCE = pathlib.Path(__file__).resolve().parents[1] / 'ops/taskplane/shadow_merge.py'
SHA = '84341b4768ad222a8e8bab34e0ed9f50db4b49bf'
# IDs/names/statuses observed on Platform #1735. GitHub connector scopes the
# query to this exact head/event; attach those query identities to replay rows.
# Negative controls mutate copies, not remote evidence.
RUNS = [
    {'name': name, 'head_sha': SHA, 'event': 'pull_request',
     'status': 'completed', 'conclusion': 'success'}
    for name in ('Source tree architecture gate', 'capability-drift',
                 'Capability audit gate', 'CI', 'Merge master evidence')
]


def load_functions(*names, response=None):
    # Load the actual source definitions without running the credential lookup
    # or starting the daemon. Transport is a supplied offline response only.
    tree = ast.parse(SOURCE.read_text())
    defs = [node for node in tree.body if isinstance(node, ast.FunctionDef)
            and node.name in names]
    env = {'re': re, 'gh': lambda *_args: response}
    exec(compile(ast.Module(body=defs, type_ignores=[]), str(SOURCE), 'exec'), env)
    return env


def observe(rows, count=None, status=200):
    response = (status, {'workflow_runs': rows, 'total_count': len(rows) if count is None else count})
    env = load_functions('ci_gate', '_classify_ci_observation', response=response)
    return env['ci_gate']('cxs503/TensorPlatform', SHA)[0]


def test_observed_green_replay():
    assert observe(RUNS)


@pytest.mark.parametrize('changes', [
    {'conclusion': 'failure'}, {'status': 'queued', 'conclusion': None},
    {'status': 'in_progress', 'conclusion': None}, {'conclusion': 'cancelled'},
    {'head_sha': 'a'*40}, {'event': 'push'},
])
def test_nonfirst_bad_row_cannot_look_green(changes):
    assert not observe(RUNS[:-1] + [{**RUNS[-1], **changes}])


def test_truncated_response_is_not_green():
    assert not observe(RUNS, count=6)


def test_http_failure_is_not_green():
    assert not observe(RUNS, status=503)


def test_empty_is_not_green():
    assert not observe([])


def test_same_head_must_be_reobserved():
    main = next(n for n in ast.parse(SOURCE.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == 'main')
    # Guard against restoring a same-SHA early continue before judge().
    for n in ast.walk(main):
        if isinstance(n, ast.If) and 'last_sha' in ast.unparse(n.test):
            assert not any(isinstance(x, ast.Continue) for x in ast.walk(n))


@pytest.mark.parametrize('status,detail,expected', [
    (200, {'state': 'open', 'head': {'sha': SHA}, 'merged_at': None}, None),
    (503, {'state': 'closed', 'head': {'sha': SHA}}, None),
    (200, {'state': 'closed', 'head': {'sha': 'a'*40}}, None),
    (200, {'state': 'closed', 'head': {'sha': SHA}, 'merged_at': None}, 'closed'),
    (200, {'state': 'closed', 'head': {'sha': SHA}, 'merged_at': '2026-12-31T17:00:00Z'}, 'merged'),
])
def test_terminal_outcome_requires_same_head_and_closed(status, detail, expected):
    env = load_functions('_terminal_outcome')
    assert env['_terminal_outcome'](status, detail, SHA) == expected
