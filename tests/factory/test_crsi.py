import json
from pathlib import Path
import sys
import threading
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'tools/factory'))
from crsi import contract, run, select, trial, validate_result


def result(admissible, score=None):
    return {'schema': 'experiment-result/v1', 'execution_completed': True,
            'admissible': admissible, 'score': score, 'metrics': {}}


@pytest.mark.parametrize('base,candidate,promote', [
    (result(False), result(False), False),
    (result(True, 1), result(False), False),
    (result(False), result(True, 4), True),
    (result(True, 4), result(True, 3), True),
    (result(True, 3), result(True, 3), False),
    (result(True, 3), result(True, 4), False),
])
def test_selection_requires_qualification_and_strict_improvement(base, candidate, promote):
    assert select(base, candidate) is promote


@pytest.mark.parametrize('data', [result(True, float('nan')), result(True, True),
                                  result(False, 0), dict(result(True, 1), execution_completed=False)])
def test_invalid_measurements_cannot_win(data):
    with pytest.raises(ValueError): validate_result(data)


def fixture_registry(root):
    repo = root/'domain'; repo.mkdir()
    script = repo/'runner.py'
    script.write_text('''import argparse,json,pathlib
p=argparse.ArgumentParser();p.add_argument('--candidate');p.add_argument('--output');a=p.parse_args()
o=pathlib.Path(a.output);o.mkdir(exist_ok=True)
good=a.candidate=='candidate'
(o/'experiment-result.json').write_text(json.dumps({'schema':'experiment-result/v1','execution_completed':True,'admissible':good,'score':1 if good else None,'metrics':{'counter':1}}))
''')
    spec = {'repository': str(repo), 'python': sys.executable, 'runner': 'runner.py',
            'protected_paths': ['runner.py'], 'baseline': 'baseline',
            'candidates': {'baseline': 'original', 'candidate': 'proposed'},
            'timeout_seconds': 10, 'description': 'controlled domain fixture'}
    config = root/'config'; config.mkdir()
    path = config/'experiment-adapters.v1.json'
    path.write_text(json.dumps({'schema': 'experiment-registry/v1', 'capabilities': {'fixture-v1': spec}}))
    return path, spec, script


def test_real_cli_rounds_keep_memory_across_models_and_reject_changed_evaluator(tmp_path):
    registry, spec, script = fixture_registry(tmp_path)
    class Soul:
        def __init__(self): self.records = []
        def observe(self, record, source, mid): self.records.append((record, source, mid))
        def checkpoint(self, *args, **kwargs): pass
    soul = Soul(); prompts = []
    def infer(prompt, schema):
        if 'prediction_status' in schema['properties']:
            return {'data': {'prediction_status': 'partial', 'lesson': 'Retain failures.',
                'next_hypothesis': 'Compare another qualified configuration.', 'limitations': ['Fixture only.']},
                'usage': {'calls': 1}}
        prompts.append(prompt)
        return {'data': {'candidate_id': schema['properties']['candidate_id']['enum'][0],
            'root_cause_hypothesis': 'test hypothesis', 'predicted_outcome': 'qualifies',
            'reason': 'bounded configuration'}, 'usage': {'calls': 1}}
    for mid, model in [(1, 'model-a'), (2, 'model-b')]:
        folder = tmp_path/f'm{mid}'; folder.mkdir()
        mission = {'id': mid, 'model': model, 'goal': json.dumps(
            {'schema': 'crsi-experiment/v1', 'capability': 'fixture-v1'})}
        report, _, success, _ = run(tmp_path, {'agent_session_id': 'resident'}, mission,
            folder, infer, soul, time.monotonic()+20, threading.Event(), lambda *args: None)
        assert success
        assert report['optimizer_memory']['selected_candidate'] == 'candidate'
    assert 'model-a' in prompts[1]  # Actual prior evidence enters the next model's prompt.
    assert soul.records[0][0]['candidate_promoted'] is True
    assert soul.records[1][0]['candidate_promoted'] is False
    assert len(list((tmp_path/'.runtime/crsi/fixture-v1').glob('round-*.json'))) == 2
    assert soul.records[0][0]['optimizer_reflection']['status'] == 'model-analysis-not-independent-verification'
    script.write_text(script.read_text()+'\n# changed evaluator\n')
    with pytest.raises(ValueError, match='contract changed'):
        run(tmp_path, {'agent_session_id': 'resident'}, mission, folder, infer, soul,
            time.monotonic()+20, threading.Event(), lambda *args: None)


def test_protected_symlink_is_not_an_input(tmp_path):
    registry, spec, script = fixture_registry(tmp_path)
    script.unlink(); script.symlink_to('/etc/hostname')
    with pytest.raises(ValueError, match='escapes|symlink'):
        contract(registry, 'fixture-v1')


def test_trial_timeout_stops_real_process(tmp_path):
    registry, spec, script = fixture_registry(tmp_path)
    script.write_text('import time\ntime.sleep(60)\n')
    spec['timeout_seconds'] = .1
    with pytest.raises(TimeoutError):
        trial(spec, 'candidate', tmp_path/'output', time.monotonic()+5, threading.Event())
    assert (tmp_path/'output-process.log').exists()


def test_provider_failure_is_retained_as_optimizer_failure_not_numerical_data(tmp_path):
    fixture_registry(tmp_path)
    class Soul:
        def observe(self, *args): pass
    def broken(*args): raise RuntimeError('provider failed')
    folder = tmp_path/'delivery'; folder.mkdir()
    mission = {'id': 1, 'model': 'provider-a', 'goal': json.dumps(
        {'schema': 'crsi-experiment/v1', 'capability': 'fixture-v1'})}
    with pytest.raises(RuntimeError):
        run(tmp_path, {'agent_session_id': 'resident'}, mission, folder, broken, Soul(),
            time.monotonic()+5, threading.Event(), lambda *args: None)
    memory = tmp_path/'.runtime/crsi/fixture-v1'
    attempt = json.loads(next(memory.glob('attempt-*.json')).read_text())
    assert attempt['stage'] == 'proposal'
    assert attempt['candidate_promoted'] is False
    assert not list(memory.glob('round-*.json'))
