#!/usr/bin/env python3
"""Dispatch a bounded registered experiment to an existing platform resident."""
import argparse
import json
from pathlib import Path
import time
import httpx


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', required=True)
    p.add_argument('--round', type=int, required=True)
    p.add_argument('--capability', default='tensorfvm-aff1-momentum-v1')
    p.add_argument('--after-mission', type=int, help='Wait for prior automatic acceptance/terminal outcome')
    p.add_argument('--max-wall-seconds', type=int, default=2400)
    a = p.parse_args(); root = Path(__file__).resolve().parents[1]
    registry = Path(os.getenv('TP_EXPERIMENT_ADAPTERS_CONFIG', root/'config/experiment-adapters.v1.json'))
    if not registry.is_file():
        raise SystemExit('experiment adapter registry is not configured')
    spec = json.loads(registry.read_text())['capabilities'][a.capability]
    accounts = json.loads((root/'.runtime/local-accounts.json').read_text())['accounts']
    with httpx.Client(base_url='http://127.0.0.1:8013/factory-v2/api/v1', trust_env=False, timeout=30) as c:
        login = c.post('/auth/login', json={'username': 'admin', 'password': accounts['admin']})
        login.raise_for_status(); c.headers['Authorization'] = 'Bearer '+login.json()['access_token']
        if a.after_mission:
            terminal = json.loads((root/'backend/contracts/mission_status_vocab.v1.json').read_text())['terminal']
            until = time.monotonic()+3600
            while True:
                prior = c.get(f'/tensor/missions/{a.after_mission}'); prior.raise_for_status()
                status = prior.json()['status']
                if status in terminal: break
                if time.monotonic() > until: raise TimeoutError('prior round did not finish within one hour')
                print(json.dumps({'waiting_for': a.after_mission, 'status': status}), flush=True)
                time.sleep(15)
        r = c.get('/tensor/factory/agents'); r.raise_for_status()
        resident = next(s for s in r.json()['sessions'] if s['model'] == a.model and s['enabled'])
        body = {'repo': 'TensorFVM', 'base_ref': '67aad7217a32219ee6dcfb5bd1afc9baf3d01c94',
            'runner': 'native', 'model': a.model, 'worker_role': resident['role'],
            'agent_session_id': resident['agent_session_id'],
            'task_key': f'crsi-experiment-v1:{a.capability}:round{a.round}',
            'goal': json.dumps({'schema': 'crsi-experiment/v1', 'capability': a.capability,
                'objective': '接续已有 SUBOFF 案例，执行冻结输入对照，保存预测、失败与优化经验。不得将子问题通过宣称为完整 SST 或 Cp/Cd 精度达标。'}, ensure_ascii=False),
            'budget': {'max_wall_seconds': a.max_wall_seconds, 'max_tokens': 100000, 'max_tool_calls': 100},
            'difficulty': 3, 'task_class': 'research',
            'problem_tree': ['已有案例当前在哪个数值阶段未通过？',
                '冻结输入和评估器下允许的候选配置能否改善既定资格？',
                '如何保留失败并跨模型继承优化经验而不改变判据？'],
            'baseline_summary': spec['description'],
            'baseline_gap': '需要平台智能体实际提出候选、执行固定输入对照、按适配器资格选择或回退并保存Soul经验；任务交付不等于最终领域认证。',
            'acceptance_criteria': [
                {'metric': 'verified.paired_experiments', 'target': 2, 'tolerance': 0,
                 'statement': '实际执行基线与候选，绑定原场与日志哈希。'},
                {'metric': 'verified.frozen_contract_matches', 'target': 'true', 'tolerance': 'exact',
                 'statement': '冻结输入、源码与评估器一致；只有适配器资格通过且比较改善才选用，否则保留基线。'},
                {'metric': 'verified.optimizer_memory_written', 'target': 'true', 'tolerance': 'exact',
                 'statement': '预测、实测及不利结果写入优化经验和Soul；区分适配器数值资格与最终领域验证，不越过证据宣称物理精度达标。'}]}
        result = c.post('/tensor/missions', json=body); result.raise_for_status(); data = result.json()
        path = root/f'.runtime/crsi-dispatch-round{a.round}.json'
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        print(json.dumps({k: data.get(k) for k in ['id', 'status', 'agent_session_id']}, ensure_ascii=False))


if __name__ == '__main__': main()
