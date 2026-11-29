import json
from pathlib import Path
from types import SimpleNamespace
import time
import sys

import pytest

from services import soul_runtime
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/factory'))
from test_soul_runtime import _agent, _session, _observe, SOUL
from working_memory import WorkingMemory, research_digest
from persona import Persona
from model_runtime import infer


def test_old_nested_memory_survives_more_than_scan_limit_and_expands(factory):
    c= factory['client'];h=factory['headers'];a=_agent(c,h,'memory-long-history');aid=a['agent_id']
    s=_session(c,h,aid)
    r=_observe(c,h,aid,key='critical-old',payload={'detail':{'lesson':'criticaloldhypothesis failed with original inputs','evidence_refs':['run:old']},'filler':'x'*12000})
    assert r.status_code==200
    eid=r.json()['event']['event_id']
    # Insert through the existing runtime, using one transaction to keep this
    # scale regression cheap. No production DB is touched.
    from sqlalchemy.orm import Session
    with Session(factory['engine']) as db:
        for n in range(420):
            soul_runtime.observe(db,organization_id=1,agent_id=aid,event_type='observation',source='noise',payload={'text':f'unrelated newest noise {n}'},idempotency_key=f'noise-{n}')
    r=c.post(SOUL+'/recall',headers=h(3),json={'agent_id':aid,'task_context':'criticaloldhypothesis','max_chars':1200})
    assert r.status_code==200,r.text
    d=r.json();hit=next(x for x in d['matches'] if x['event_id']==eid)
    assert hit['payload_truncated'] and hit['verification_status']=='observed'
    assert len(soul_runtime.canonical(d['matches']))==d['chars_used']<=1200
    r=c.get(SOUL+f'/events/{eid}?agent_id={aid}&offset=0&limit=300',headers=h(3));assert r.status_code==200
    assert r.json()['has_more'] and 'criticaloldhypothesis' in r.json()['content']
    peer=_agent(c,h,'memory-other-agent')
    assert c.get(SOUL+f"/events/{eid}?agent_id={peer['agent_id']}",headers=h(3)).status_code==403
    assert c.get(SOUL+f'/events/{eid}',headers=h(7)).status_code==404


def test_prepare_does_not_drop_only_oversized_memory_or_exceed_budget(factory):
    c=factory['client'];h=factory['headers'];a=_agent(c,h,'memory-large-payload');s=_session(c,h,a['agent_id'])
    _observe(c,h,a['agent_id'],key='large',payload={'lesson':{'text':'persistentcritical finding '+'a'*24000},'evidence_refs':['run:important']})
    for budget in [900,6000,12000]:
        r=c.post(SOUL+'/prepare',headers=h(3),json={'session_id':s['session_id'],'task_context':'persistentcritical','max_chars':budget});assert r.status_code==200
        d=r.json();mem=next(x for x in d['sections'] if x['kind']=='memories')['items']
        assert len(mem)==d['recall']['count']==1
        assert d['chars_used']==len(soul_runtime.canonical(d['sections']))<=budget
        assert 'persistentcritical' in json.dumps(mem)
        assert d['truncated']


def test_negative_history_and_handoffs_survive_reads_restart_and_model_switch(tmp_path):
    p=tmp_path/'session';m=WorkingMemory(p,'agent-a')
    m.append('execution.poll',{'session_id':'command-1'},{'returncode':7,'log_path':'/evidence/failed.log'},task_id=10,decision='original solver attempt failed')
    for n in range(45):m.append('repository.read',{'path':f'source-{n}.py'},{'sha256':str(n)},task_id=11)
    restored=WorkingMemory(p,'agent-a').context('solver failed')
    assert restored['events_total']==46
    assert any(x['outcome']=='failed' for x in restored['selected'])
    persona=Persona(p,'agent-a');tools=SimpleNamespace(persona=persona,memory_context='solver failed')
    prompts=[]
    def generate(prompt,schema,**kw):prompts.append((kw['model'],prompt));return {'data':{},'usage':{}}
    for model in ['claude-fixture','qwen-fixture']:
        if model=='qwen-fixture':m.append('execution.poll',{}, {'error_class':'FreshFailure'},decision='new evidence between calls')
        infer(generate,'continue',{},root=tmp_path,resident={'model':model,'agent_session_id':'agent-a'},tools=tools,deadline=time.monotonic()+5,event=lambda *a:None)
    assert all('original solver attempt failed' in text and '/evidence/failed.log' in text for _,text in prompts)
    assert all('choosing and revising the approach' in text for _,text in prompts)
    assert 'FreshFailure' not in prompts[0][1] and 'FreshFailure' in prompts[1][1]
    deliveries=[json.loads(s) for s in (p/'memory-deliveries.jsonl').read_text().splitlines()]
    assert len(deliveries)==2 and deliveries[-1]['working_events_total']==47
    assert all(r['operating_contract']=='agent-operating-contract/v1' for r in deliveries)
    history=[{'mission_id':10,'tool':'run','observation':{'returncode':7},'hypothesis':'check old hypothesis'}, {'mission_id':11,'tool':'remember','arguments':{'findings':'failure retained','next_step':'change implementation'},'observation':{}}]
    history += [{'tool':'read','observation':{}}]*50
    digest=research_digest(history,tmp_path)
    assert digest['negative_evidence'][0]['mission_id']==10
    assert 'change implementation' in digest['handoffs'][0]['handoff']
    with pytest.raises(ValueError,match='identity mismatch'):WorkingMemory(p,'agent-b').context()


def test_soul_checkpoint_restores_working_memory_and_plan_after_model_switch(factory,tmp_path,monkeypatch):
    from test_resident_soul import API,create_resident
    from resident_soul import ResidentSoul
    monkeypatch.setenv('FACTORY_ALLOWED_MODELS','gpt-6.1-sol,qwen3.8-27b')
    sid=create_resident(factory,'memory-full-restart');first=ResidentSoul(API(factory),tmp_path,sid)
    WorkingMemory(first.persona.folder,sid).append('execution.poll',{}, {'returncode':7,'log_path':'/evidence/failure'},task_id=None,decision='failed experiment needs a changed implementation')
    first.handoff({'findings':'Original assumption failed','next_step':'Change implementation before rerunning','evidence_refs':['run:failure']},None)
    first.finish_task(None,'Saved handoff')
    folder=first.persona.folder;folder.rename(tmp_path/'original-files-preserved')
    r=factory['client'].patch('/api/v1/tensor/factory/agents/'+sid,headers=factory['headers'](1),json={'model':'qwen3.8-27b'});assert r.status_code==200
    restored=ResidentSoul(API(factory),tmp_path,sid)
    assert restored.agent_id==first.agent_id and restored.model=='qwen3.8-27b'
    working=WorkingMemory(restored.persona.folder,sid).context('failed experiment')
    assert any(x['outcome']=='failed' and '/evidence/failure' in x['observation'] for x in working['selected'])
    assert 'Change implementation before rerunning' in json.dumps(restored.prepare('Original assumption failed'))


def test_backfill_retains_original_journal_and_does_not_import_twice(tmp_path):
    import runpy,uuid
    backfill=runpy.run_path(str(Path(__file__).resolve().parents[2]/'scripts/backfill_resident_memory.py'))['backfill']
    sid=str(uuid.uuid4());base=tmp_path/'.runtime/research-workspaces/1';base.mkdir(parents=True)
    rows=[{'mission_id':1,'tool':'run','observation':{'returncode':7},'hypothesis':'attempt failed'},
          {'mission_id':1,'tool':'remember','observation':{'findings':'old assumption failed','next_step':'change implementation'},'arguments':{'next_step':'change implementation'}},
          {'mission_id':1,'tool':'read','observation':{}}]
    p=base/'journal.jsonl';p.write_text(''.join(json.dumps(r)+'\n' for r in rows));original=p.read_bytes()
    objectives=[{'id':1,'agent_session_id':sid}]
    assert backfill(tmp_path,objectives)[0]['imported_events']==2
    assert not (tmp_path/'.runtime/sessions').exists()
    assert backfill(tmp_path,objectives,True)[0]['imported_events']==2
    assert backfill(tmp_path,objectives,True)[0]['imported_events']==0
    assert p.read_bytes()==original
    assert 'change implementation' in json.dumps(WorkingMemory(tmp_path/'.runtime/sessions'/sid,sid).context())
