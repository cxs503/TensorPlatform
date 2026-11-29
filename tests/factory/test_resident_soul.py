import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/factory'))
from resident_soul import ResidentSoul


def create_resident(factory,worker='soul-resident'):
    r=factory['client'].post('/api/v1/tensor/factory/agents',headers=factory['headers'](1),json={'worker_id':worker,'role':'platform','model':'gpt-6.1-sol','user_id':3})
    assert r.status_code==200,r.text
    return r.json()['agent_session_id']


class API:
    def __init__(self,factory,uid=3):self.factory=factory;self.uid=uid
    def call(self,method,path,body=None):
        response=self.factory['client'].request(method,'/api/v1'+path,headers=self.factory['headers'](self.uid),json=body)
        assert response.status_code==200,response.text
        return response.json()


def test_resident_binding_idempotent_and_owner_checked(factory):
    sid=create_resident(factory)
    path=f'/api/v1/tensor/factory/agents/{sid}/soul'
    client=factory['client'];headers=factory['headers']
    assert client.post(path).status_code==401
    assert client.post(path,headers=headers(5)).status_code==403
    first=client.post(path,headers=headers(3));assert first.status_code==200,first.text
    second=client.post(path,headers=headers(3));assert second.status_code==200,second.text
    for k in ['agent_id','session_id','binding_id']:assert first.json()[k]==second.json()[k]
    assert second.json()['checkpoint']['version']==1
    rows=client.get('/api/v1/tensor/factory/agents',headers=headers(1)).json()['sessions']
    assert next(r for r in rows if r['agent_session_id']==sid)['soul']['last_restored_version']==1


def test_runtime_memory_profile_and_checkpoint_survive_restart(factory,tmp_path):
    sid=create_resident(factory,'soul-runtime-restart');api=API(factory)
    soul=ResidentSoul(api,tmp_path,sid)
    soul.persona.update({'name':'test-agent','goals':['持续保留经验']})
    soul.persona.append('恢复后应召回的向量验证经验',evidence_refs=['test:restart'])
    previous=soul.version
    restored=ResidentSoul(API(factory),tmp_path,sid)
    assert restored.agent_id==soul.agent_id
    assert restored.session_id==soul.session_id
    assert restored.version==previous
    assert restored.persona.read()['name']=='test-agent'
    recalled=restored.persona.search('向量验证经验')
    assert any('向量验证经验' in json.dumps(x['payload'],ensure_ascii=False) for x in recalled['matches'])
    assert all(x['verification_status']=='observed' for x in recalled['matches'])
    assert restored.prepare('向量验证经验')['transcript_dump'] is False
    # Import is repeatable, with no duplicate legacy memory events.
    from sqlalchemy import text
    with factory['engine'].connect() as db:
        count=db.execute(text("SELECT count(*) FROM factory_memory_events WHERE agent_id=:aid AND source='legacy-persona-memory'"),{'aid':soul.agent_id}).scalar()
    assert count==1


def test_model_switch_preserves_soul_identity_and_state(factory,tmp_path,monkeypatch):
    monkeypatch.setenv("FACTORY_ALLOWED_MODELS","gpt-6.1-sol,qwen3.8-27b")
    sid=create_resident(factory,'soul-model-switch');first=ResidentSoul(API(factory),tmp_path,sid)
    first.persona.update({'name':'persistent'})
    r=factory['client'].patch('/api/v1/tensor/factory/agents/'+sid,headers=factory['headers'](1),json={'model':'qwen3.8-27b'})
    assert r.status_code==200,r.text
    second=ResidentSoul(API(factory),tmp_path,sid)
    assert second.agent_id==first.agent_id
    assert second.persona.read()['name']=='persistent'
    binding=second.api.call('GET','/tensor/soul/sessions/'+second.session_id)['session']['model_binding_id']
    assert second.api.call('GET','/tensor/soul/bindings/'+binding)['binding']['model']=='qwen3.8-27b'
