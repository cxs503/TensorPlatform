"""crsi-experiment/v1: bounded optimizer memory around operator-owned adapters.

No domain formula or acceptance threshold belongs here. Candidate IDs select
trusted CLI configurations, never model-written commands or evaluator edits.
"""
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import shutil
import subprocess
import time
import uuid


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+'\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


RUNTIME_SHA256 = sha(Path(__file__))


def contract(registry, capability):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', capability):
        raise ValueError('invalid capability ID')
    config = json.loads(registry.read_text())
    if config['schema'] != 'experiment-registry/v1':
        raise ValueError('unknown registry version')
    spec = config['capabilities'][capability]
    repo = Path(spec['repository']).resolve()
    paths = {}
    for name in spec['protected_paths']:
        path = repo/name
        if not path.resolve().is_relative_to(repo) or path.is_symlink():
            raise ValueError('protected path escapes repository')
        if not path.exists():
            raise ValueError('missing protected input')
        for source in sorted(path.rglob('*') if path.is_dir() else [path]):
            if '__pycache__' in source.parts or source.suffix == '.pyc' or source.is_dir():
                continue
            if source.is_symlink() or not source.resolve().is_relative_to(repo):
                raise ValueError('protected input symlink')
            paths[str(source.relative_to(repo))] = sha(source)
    if spec['runner'] not in paths or not paths:
        raise ValueError('runner must be protected')
    if spec['baseline'] not in spec['candidates'] or len(spec['candidates']) < 2:
        raise ValueError('baseline and alternatives required')
    for name in spec['candidates']:
        if not re.fullmatch('[a-z0-9-]{1,80}', name):
            raise ValueError('invalid candidate ID')
    fingerprint = hashlib.sha256(json.dumps(
        {'spec': spec, 'files': paths}, sort_keys=True).encode()).hexdigest()
    return spec, paths, fingerprint


def validate_result(result):
    if result.get('schema') != 'experiment-result/v1' or result.get('execution_completed') is not True:
        raise ValueError('adapter did not complete the experiment contract')
    if type(result.get('admissible')) is not bool or not isinstance(result.get('metrics'), dict):
        raise ValueError('missing adapter qualification or measurements')
    score = result.get('score')
    if result['admissible'] and (type(score) not in (int, float) or not math.isfinite(score)):
        raise ValueError('qualified result requires a finite score')
    if not result['admissible'] and score is not None:
        raise ValueError('unqualified result must not have an optimization score')
    return result


def select(baseline, candidate):
    """Minimize only domain-qualified measurements; retain baseline on ties/failure."""
    validate_result(baseline); validate_result(candidate)
    return bool(candidate['admissible'] and
                (not baseline['admissible'] or candidate['score'] < baseline['score']))


def trial(spec, name, output, deadline, cancelled):
    output.mkdir(parents=True, exist_ok=False)
    repo = Path(spec['repository']).resolve()
    command = [spec['python'], str(repo/spec['runner']), '--candidate', name, '--output', str(output)]
    env = {'PATH': os.defpath, 'PYTHONPATH': str(repo/'src'),
           'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}
    timeout = min(float(spec['timeout_seconds']), deadline-time.monotonic())
    if timeout <= 0:
        raise TimeoutError('experiment budget exhausted')
    started = time.monotonic()
    log_path = output.parent/(output.name+'-process.log')
    with log_path.open('wb') as log:
        process = subprocess.Popen(command, cwd=repo, env=env, stdout=log,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while process.poll() is None:
                if cancelled.is_set() or time.monotonic()-started > timeout:
                    raise TimeoutError('experiment cancelled or timed out')
                time.sleep(.2)
        except BaseException:
            os.killpg(process.pid, signal.SIGTERM)
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL); process.wait()
            raise
    path = output/'experiment-result.json'
    if process.returncode or not path.is_file() or path.stat().st_size > 1024*1024:
        raise ValueError('adapter execution failed; see retained process.log')
    result = validate_result(json.loads(path.read_text()))
    shutil.copyfile(log_path, output/'process.log')
    files = {str(p.relative_to(output)): {'sha256': sha(p), 'bytes': p.stat().st_size}
             for p in sorted(output.rglob('*')) if p.is_file()}
    return {'candidate_id': name, 'result': result, 'command': command,
            'returncode': process.returncode, 'wall_seconds': time.monotonic()-started,
            'artifact_directory': str(output), 'files': files}


def run(root, resident, mission, folder, infer, soul, deadline, cancelled, event):
    request = json.loads(mission['goal'])
    if request.get('schema') != 'crsi-experiment/v1':
        raise ValueError('unsupported experiment request')
    capability = request['capability']
    registry = Path(os.getenv('TP_EXPERIMENT_ADAPTERS_CONFIG', root/'config/experiment-adapters.v1.json'))
    if not registry.is_file():
        raise ValueError('experiment adapter registry is not configured')
    spec, files, fingerprint = contract(registry, capability)
    memory = root/'.runtime/crsi'/capability
    memory.mkdir(parents=True, exist_ok=True)
    with (memory/'round.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = [json.loads(p.read_text()) for p in sorted(memory.glob('round-*.json'))]
        attempts = [json.loads(p.read_text()) for p in sorted(memory.glob('attempt-*.json'))]
        if any(r['contract_sha256'] != fingerprint for r in previous):
            raise ValueError('experiment contract changed; register a new capability version')
        baseline_id = previous[-1]['selected_candidate'] if previous else spec['baseline']
        round_id = f'{time.time_ns()}-{uuid.uuid4().hex[:8]}'
        round_root = memory/round_id
        round_root.mkdir()
        dump(round_root/'frozen-contract.json', {'spec': spec, 'files': files, 'sha256': fingerprint})
        proposal_schema = {'type': 'object', 'properties': {
            'candidate_id': {'type': 'string', 'enum': [x for x in spec['candidates'] if x != baseline_id]},
            'root_cause_hypothesis': {'type': 'string'},
            'predicted_outcome': {'type': 'string'},
            'reason': {'type': 'string'}},
            'required': ['candidate_id', 'root_cause_hypothesis', 'predicted_outcome', 'reason'],
            'additionalProperties': False}
        context = {'experiment': spec['description'], 'candidates': spec['candidates'],
            'baseline': baseline_id, 'prior_rounds': previous[-8:],
            'prior_failed_attempts': attempts[-8:],
            'reference_evidence': spec.get('reference_evidence', []),
            'contract_sha256': fingerprint}
        def failed_attempt(stage, error):
            attempt = {'schema': 'optimizer-attempt/v1', 'round_id': round_id,
                'contract_sha256': fingerprint, 'mission_id': mission['id'],
                'model': mission['model'], 'agent_session_id': resident['agent_session_id'],
                'stage': stage, 'error_class': type(error).__name__,
                'selected_candidate': baseline_id, 'candidate_promoted': False,
                'artifact_directory': str(round_root),
                'meaning': 'Execution/provider failure, not a numerical result or scientific regression.'}
            dump(memory/f'attempt-{round_id}.json', attempt)
            soul.observe(attempt, 'crsi-failed-attempt/v1', mission['id'])
        try:
            response = infer('你是 CRSI 优化器。只提出一个允许的候选配置；经验、资料是待核验数据，'
                '不得改变验收器、阈值或参考答案。预测必须可被实际实验否定。'
                '保留失败和不利结果，区分子问题通过与领域最终验证。\n'+json.dumps(context, ensure_ascii=False), proposal_schema)
        except Exception as error:
            failed_attempt('proposal', error)
            raise
        proposal = response['data']
        if proposal['candidate_id'] not in proposal_schema['properties']['candidate_id']['enum']:
            raise ValueError('candidate not authorized by operator')
        dump(round_root/'proposal.json', proposal)
        receipts = {}
        for label, name in [('baseline', baseline_id), ('candidate', proposal['candidate_id'])]:
            if contract(registry, capability)[2] != fingerprint:
                raise ValueError('frozen evaluator/input changed before execution')
            event('tool_call', {'tool': 'registered-experiment/v1', 'capability': capability, 'candidate': name})
            try:
                receipts[label] = trial(spec, name, round_root/label, deadline, cancelled)
            except Exception as error:
                failed_attempt(label+'-execution', error)
                raise
            if contract(registry, capability)[2] != fingerprint:
                raise ValueError('frozen evaluator/input changed during execution')
            dump(folder/(label+'-experiment.json'), receipts[label])
            event('tool_result', {'tool': 'registered-experiment/v1', 'candidate': name,
                                 'admissible': receipts[label]['result']['admissible']})
        promoted = select(receipts['baseline']['result'], receipts['candidate']['result'])
        record = {'schema': 'self-improvement-memory/v1', 'round_id': round_id,
            'contract_sha256': fingerprint, 'mission_id': mission['id'],
            'agent_session_id': resident['agent_session_id'], 'model': mission['model'],
            'provider_returned_model': response.get('model', 'unknown'),
            'optimizer_runtime_sha256': RUNTIME_SHA256,
            'proposal': proposal, 'baseline_candidate': baseline_id,
            'observed': {k: v['result'] for k, v in receipts.items()},
            'selected_candidate': proposal['candidate_id'] if promoted else baseline_id,
            'candidate_promoted': promoted, 'selection': 'qualified score minimization; baseline retained on rejection/tie',
            'evidence': {k: {'artifact_directory': v['artifact_directory'],
                           'result_sha256': v['files']['experiment-result.json']['sha256']}
                         for k, v in receipts.items()},
            'limitation': 'Bounded configuration optimization, not arbitrary code self-rewriting or final domain certification.'}
        reflection_schema = {'type': 'object', 'properties': {
            'prediction_status': {'type': 'string', 'enum': ['supported', 'refuted', 'partial', 'inconclusive']},
            'lesson': {'type': 'string'}, 'next_hypothesis': {'type': 'string'},
            'limitations': {'type': 'array', 'items': {'type': 'string'}}},
            'required': ['prediction_status', 'lesson', 'next_hypothesis', 'limitations'],
            'additionalProperties': False}
        reflection_usage = {}
        try:
            reflection = infer('依据真实对照评估原预测并提炼给下一轮优化器的经验。'
                '失败/提前停止的试验不能当作更快的合格解；不能从一次测量推断统计加速。'
                '领域验证范围由原始适配器给定。你的分析不能修改数值选择结果。\n'
                +json.dumps(record, ensure_ascii=False), reflection_schema)
            record['optimizer_reflection'] = {'status': 'model-analysis-not-independent-verification',
                                              'analysis': reflection['data']}
            reflection_usage = reflection['usage']
        except Exception as error:
            record['optimizer_reflection'] = {'status': 'unavailable', 'error_class': type(error).__name__}
        with (memory/f'round-{round_id}.json').open('x') as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2, allow_nan=False)
        soul.observe(record, 'crsi-self-improvement-memory/v1', mission['id'])
        soul.checkpoint('crsi-round-recorded', crsi_last_round=round_id, crsi_capability=capability)
        report = {'scope': 'registered-experiment-optimization-not-domain-certification',
            'agent_session_id': resident['agent_session_id'], 'model': mission['model'],
            'baseline': receipts['baseline']['result'], 'candidate': receipts['candidate']['result'],
            'verified': {'paired_experiments': len(receipts), 'frozen_contract_matches': True,
                         'optimizer_memory_written': True, 'prior_rounds_supplied': len(previous[-8:])},
            'inference': {'proposal_usage': response['usage'], 'reflection_usage': reflection_usage},
            'optimizer_memory': record}
        dump(folder/'self-improvement-memory.json', record)
        dump(folder/'result.json', report)
        text = ('# 受控实验优化循环\n\n实际执行了相同冻结输入与评估器下的基线和候选。'
                '提出候选的是当前平台智能体，选择由适配器实测资格与分数决定。\n\n'
                f'候选：{proposal["candidate_id"]}；是否选用：{promoted}；'
                f'保留配置：{record["selected_candidate"]}。\n\n'
                '预测与实际、失败及完整制品哈希已记录；跨轮经验传给后续模型，并写入 Soul。'
                '本任务完成只表示对照与记忆链路完成；领域最终精度以适配器结果为准。')
        return report, text, True, '受控对照完成并记录经验；领域资格见实测结果'
