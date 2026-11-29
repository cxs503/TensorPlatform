"""Evidence-linked continuity for any resident/model; observations are not facts.

The append-only event ledger is canonical. The bounded view is regenerated from
it, never an LLM-authored replacement for original evidence. No reasoning traces.
"""
import fcntl
import hashlib
import json
from pathlib import Path
import time

from platform_evidence import sanitize_evidence


def encode(value):
    return json.dumps(value, ensure_ascii=False, default=str, separators=(',', ':'))


def preview(value, limit=1200):
    text = sanitize_evidence(encode(value))
    return text[:limit]


class WorkingMemory:
    def __init__(self, folder, owner):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.owner = str(owner)
        self.path = self.folder/'working-memory.jsonl'

    def append(self, tool, arguments, observation, *, task_id=None, decision=None, refs=None):
        # Retain pointers/digests and concise outcomes, not raw file contents,
        # credentials or private model reasoning. Model decisions are unverified.
        safe_args = {k: v for k, v in arguments.items() if k in
                     ('path', 'run_id', 'command_id', 'parameters', 'event_id', 'mission_id', 'query', 'session_id')}
        safe_obs = {k: v for k, v in observation.items() if k not in
                    ('content', 'output', 'files', 'text', 'profile', 'matches', 'sections', 'payload')}
        if observation.get('error_class'):
            outcome = 'error'
        elif observation.get('running'):
            outcome = 'running'
        elif observation.get('returncode') not in (None, 0):
            outcome = 'failed'
        else:
            outcome = 'observed'
        row = {'schema': 'agent-working-memory-event/v1', 'owner': self.owner,
               'task_id': task_id, 'tool': tool, 'arguments': safe_args,
               'outcome': outcome, 'observation': preview(safe_obs),
               'decision': preview(decision, 900) if decision else None,
               'evidence_refs': refs or [], 'verification_status': 'observed', 'at': time.time()}
        # Stable fingerprint identifies equivalent outcomes without inventing
        # a new scientific result; the ledger still records each actual call.
        row['event_key'] = hashlib.sha256(encode({k: v for k, v in row.items() if k != 'at'}).encode()).hexdigest()
        with (self.folder/'working-memory.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.path.open('a') as out:
                out.write(encode(json.loads(sanitize_evidence(encode(row))))+'\n')
        return row

    def context(self, query='', budget=10000):
        from collections import deque
        from services.soul_runtime import _terms
        wanted = _terms(query)
        recent = deque(maxlen=5); failures = deque(maxlen=5); ranked = []
        count = 0
        if self.path.exists():
            buffer = ''
            for raw in self.path.open():
                buffer += raw
                try:row = json.loads(buffer)
                except json.JSONDecodeError:continue
                buffer = ''
                if row['owner'] != self.owner:
                    raise ValueError('working memory identity mismatch')
                count += 1; recent.append(row)
                if row['outcome'] in ('failed', 'error'):
                    failures.append(row)
                score = len(wanted & _terms(encode(row)))
                if score:
                    ranked.append((score, count, row))
                    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
                    del ranked[5:]
            if buffer.strip():
                raise ValueError('working memory has an incomplete record; original ledger preserved')
        selected = []; seen = set()
        # Include unresolved negative evidence even if it predates recent reads.
        for row in [*(r[2] for r in ranked), *reversed(failures), *reversed(recent)]:
            if row['event_key'] in seen:
                continue
            candidate = [*selected, row]
            if len(encode(candidate)) > budget-600:
                continue
            seen.add(row['event_key']); selected.append(row)
        return {'schema': 'agent-working-memory/v1', 'owner': self.owner,
                'events_total': count, 'selected': selected, 'ledger_path': str(self.path),
                'interpretation': 'Observed records and model-authored decisions, not validated facts. Check source version and evidence before reuse; a past failure is not necessarily still unresolved.',
                'selection': 'relevant history + negative evidence + recent actions'}


def research_digest(history, base):
    """Regenerate an incremental research handoff from the preserved journal."""
    failures = []; experiments = []; decisions = []
    for i, row in enumerate(history):
        obs = row.get('observation') or {}
        entry = {'mission_id': row.get('mission_id'), 'journal_row': i+1,
                 'tool': row.get('tool'), 'decision': str(row.get('hypothesis', ''))[:700],
                 'evidence_ref': str(Path(base)/'journal.jsonl')+f'#row={i+1}'}
        if obs.get('error_class') or obs.get('returncode') not in (None, 0):
            failures.append({**entry, 'outcome': preview(obs, 700)})
        if row.get('tool') == 'run':
            experiments.append({**entry, 'source_sha256': (obs.get('source_after') or {}).get('source_sha256'),
                                'output_directory': obs.get('output_directory'), 'returncode': obs.get('returncode')})
        if row.get('tool') in ('remember', 'checkpoint', 'blocked'):
            decisions.append({**entry, 'handoff': preview(row.get('arguments', {}), 1600)})
    return {'schema': 'research-continuity/v1', 'journal_rows': len(history),
            'negative_evidence': failures[-6:], 'experiments': experiments[-6:],
            'handoffs': decisions[-4:], 'verification_status': 'observed',
            'rule': 'Failure entries are observations, not disproved hypotheses. Reuse only after checking inputs and source version.'}
