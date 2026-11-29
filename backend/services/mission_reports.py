"""Archive completion evidence in the existing, tenant-scoped report catalog.

Contract: mission-research-report/v1. No inference or domain quality claims.
The caller holds the mission row lock and commits report + task together.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

from fastapi import HTTPException
from sqlalchemy import text

from services.factory_profile import get_factory_profile

CONTRACT = 'mission-research-report/v1'


def _attachment(mid, ref):
    profile = get_factory_profile()
    if profile is None:
        raise ValueError('artifact storage not configured')
    name = ref.get('name', '')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', name) or name in {'.', '..'}:
        raise ValueError('invalid artifact name')
    root = profile.state_root.resolve()
    folder = root / f'm{int(mid)}' / 'artifacts'
    path = folder / name
    if (folder.parent.is_symlink() or folder.is_symlink() or path.is_symlink()
            or not path.resolve().is_relative_to(root)):
        raise ValueError('artifact outside state root')
    size = ref.get('size_bytes')
    if type(size) is not int or not 0 < size <= 8_000_000 or path.stat().st_size != size:
        raise ValueError('artifact size mismatch')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ref.get('sha256'):
        raise ValueError('artifact hash mismatch')
    return raw


def archive_mission_report(db, mission, *, summary=None, checks=None, outcome=None,
                           report_id=None, author_id=None):
    """Reuse a valid report or archive a measured/evidence-limited task report."""
    mid, org = mission['id'], mission['organization_id']
    if report_id is not None:
        found = db.execute(text('''SELECT id FROM tensor_reports
            WHERE id=:rid AND mission_id=:mid AND organization_id=:org AND status='published' '''),
            {'rid': report_id, 'mid': mid, 'org': org}).scalar()
        if not found:
            raise HTTPException(422, 'report must belong to this mission and organization')
    else:
        found = db.execute(text('''SELECT id FROM tensor_reports
            WHERE mission_id=:mid AND organization_id=:org AND status='published'
            ORDER BY id DESC LIMIT 1'''), {'mid': mid, 'org': org}).scalar()
    if not found:
        result = dict(mission.get('result') or {})
        result.update(summary or {})
        evidence = result.get('evidence') or {}
        checks = checks if checks is not None else evidence.get('checks', {})
        model = result.get('model') or mission.get('model') or '未记录'
        agent = mission.get('claimed_by') or '未领取 / 未记录'
        sid = result.get('agent_session_id') or mission.get('agent_session_id') or '未记录'
        outcome = outcome or mission['status']
        headline = str(result.get('headline') or result.get('safe_reason') or outcome)
        refs = result.get('artifacts') or []
        refs = refs if isinstance(refs, list) else []
        original = next((ref for ref in refs if isinstance(ref, dict) and ref.get('name') == 'report.md'), None)
        narrative, source = '', '基于平台任务记录补归档；未生成新的实验数据。'
        if original:
            try:
                narrative = _attachment(mid, original).decode('utf-8')
                if len(narrative) > 180_000:
                    raise ValueError('report exceeds catalog body limit')
                source = f"原始报告附件 SHA256：`{original['sha256']}`；服务端已校验字节数和摘要。"
            except (OSError, ValueError, UnicodeError):
                source = '原始报告附件当前不可校验；以下仅归档平台记录，原附件及实验结论待核验。'
        if not narrative:
            snapshot = {k: result[k] for k in ('headline', 'scope', 'safe_reason', 'error_class',
                        'stop_condition', 'quality_gate', 'comparison', 'continuation') if k in result}
            snapshot['checks'] = checks or {}
            snapshot['acceptance_criteria'] = mission.get('acceptance_criteria') or []
            snapshot['artifacts'] = refs
            narrative = (f"## 摘要\n\n{headline}\n\n## 研究目标\n\n{mission['goal']}\n\n"
                '## 方法与执行记录\n\n依据已保存的任务记录归档；没有补跑实验或补写未记录的方法。\n\n'
                '## 结果与证据\n\n```json\n'+json.dumps(snapshot, ensure_ascii=False, indent=2, default=str)[:150_000]+
                '\n```\n\n## 讨论与局限\n\n未记录的实验、对照、误差和部署验证均为未验证。'
                '失败或停止任务仅形成过程记录，不作为成功成果。\n\n'
                '## 结论与下一步\n\n以任务验收状态和原始工件为准；证据缺口须由后续任务补齐。')
        markdown = (f"# 任务 #{mid} 研究报告\n\n模型：`{model}`\n\n"
            f"执行智能体：`{agent}`\n\nAgent Session：`{sid}`\n\n"
            f"归档时状态：`{outcome}`；最终状态与验收裁定见关联任务。\n\n"
            f"归档契约：`{CONTRACT}`。{source}\n\n"+narrative)
        uid = author_id or mission.get('claimed_user_id') or mission['created_by']
        found = db.execute(text('''INSERT INTO tensor_reports
            (organization_id, title, summary, scenario_key, mission_id, tags, markdown, figures, status, created_by)
            VALUES (:org,:title,:summary,:repo,:mid,CAST(:tags AS jsonb),:markdown,'[]'::jsonb,'published',:uid)
            RETURNING id'''), {'org': org, 'title': f"任务 #{mid} · {mission['repo']} 研究报告"[:200],
                'summary': headline[:500], 'repo': mission['repo'][:120], 'mid': mid,
                'tags': json.dumps(['task-archive', CONTRACT]), 'markdown': markdown, 'uid': uid}).scalar()
    db.execute(text('''UPDATE tensor_dev_missions SET report_id=:rid, report_owed=FALSE
        WHERE id=:mid AND organization_id=:org'''), {'rid': found, 'mid': mid, 'org': org})
    return found
