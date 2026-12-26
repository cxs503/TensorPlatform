"""Durable objectives continue past failed attempts and successful cycle delivery."""
import json
from sqlalchemy import text
from api import factory_objectives

from mission_goals import regression_goal


def call(f, method, path, ident=1, **kw):
    return f['client'].request(method,'/api/v1'+path,headers=f['headers'](ident),**kw)


def setup(f, monkeypatch):
    spec={'project':'factory-project','daily_mission_limit':2,'goal_description':'Diagnose and repair a solver with fixed evidence',
          'max_steps':12,'mission_wall_seconds':300}
    monkeypatch.setattr(factory_objectives,'packages',lambda:{'fixture-v1':spec})
    r=call(f,'POST','/tensor/factory/agents',json={'worker_id':'researcher','role':'platform','model':'gpt-6.1-sol','user_id':3})
    assert r.status_code==200,r.text
    sid=r.json()['agent_session_id']
    goal = regression_goal(
        "Stop further solver work only after a mechanically verified qualification.",
        test_verified_goal_closes_without_dispatching_more_work,
    )
    r = call(f, 'POST', '/tensor/missions', json={'repo': 'factory-project', 'goal': goal,
        'runner':'native','model':'gpt-6.1-sol','agent_session_id':sid})
    assert r.status_code==200,r.text
    mid=r.json()['id']
    with f['engine'].begin() as db:db.execute(text("UPDATE tensor_dev_missions SET status='failed',result='{}'::jsonb WHERE id=:id"),{'id':mid})
    r=call(f,'POST','/tensor/factory/objectives',json={'root_mission_id':mid,'package_id':'fixture-v1'})
    assert r.status_code==200,r.text
    return r.json()['id'],mid,sid


def test_failed_round_continues_same_model_and_cycle_success_does_not_close_goal(factory,monkeypatch):
    oid,mid,sid=setup(factory,monkeypatch)
    again=call(factory,'POST','/tensor/factory/objectives',json={'root_mission_id':mid,'package_id':'fixture-v1'})
    assert again.json()['id']==oid
    r=call(factory,'POST','/tensor/factory/objectives/tick');assert r.status_code==200,r.text
    child=r.json()['items'][0]['next_mission_id']
    assert call(factory,'POST','/tensor/factory/objectives/tick').json()['items']==[]
    m=call(factory,'GET',f'/tensor/missions/{child}').json()
    assert str(m['agent_session_id'])==sid and m['model']=='gpt-6.1-sol' and m['parent_mission_id']==mid
    assert m['acceptance_criteria_sha256'] and json.loads(m['goal'])['objective_id']==oid
    with factory['engine'].begin() as db:db.execute(text("UPDATE tensor_dev_missions SET status='succeeded',result=:r WHERE id=:id"),
        {'id':child,'r':json.dumps({'continuation':{'action':'continue','mechanically_verified':False}})})
    with factory['engine'].begin() as db:db.execute(text("UPDATE factory_research_objectives SET next_attempt_at=now() WHERE id=:id"),{'id':oid})
    nxt=call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]['next_mission_id']
    assert nxt!=child
    with factory['engine'].begin() as db:db.execute(text("UPDATE tensor_dev_missions SET status='failed' WHERE id=:id"),{'id':nxt})
    with factory['engine'].begin() as db:db.execute(text("UPDATE factory_research_objectives SET next_attempt_at=now() WHERE id=:id"),{'id':oid})
    row=call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]
    assert row['state']=='waiting_budget'
    assert call(factory,'GET','/tensor/factory/objectives',7).json()['items']==[]


def test_goal_requires_mechanical_pass_and_stops_are_respected(factory,monkeypatch):
    oid,mid,sid=setup(factory,monkeypatch)
    with factory['engine'].begin() as db:db.execute(text("UPDATE tensor_dev_missions SET status='stopped' WHERE id=:id"),{'id':mid})
    row=call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]
    assert row['state']=='stopped'
    assert call(factory,'POST','/tensor/factory/objectives',7,json={'root_mission_id':mid,'package_id':'fixture-v1'}).status_code==404
    assert call(factory,'POST','/tensor/factory/objectives/tick',5).status_code==403


def test_verified_goal_closes_without_dispatching_more_work(factory,monkeypatch):
    oid,mid,_=setup(factory,monkeypatch)
    with factory['engine'].begin() as db:db.execute(text("UPDATE tensor_dev_missions SET status='succeeded',result=:r WHERE id=:id"),
        {'id':mid,'r':json.dumps({'continuation':{'action':'goal-complete','mechanically_verified':True}})})
    assert call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]['state']=='resolved'
    assert call(factory,'POST','/tensor/factory/objectives/tick').json()['items']==[]


def test_retry_backoff_is_durable_and_expires_without_resetting_it(factory,monkeypatch):
    oid,mid,_=setup(factory,monkeypatch)
    with factory['engine'].begin() as db:db.execute(text("UPDATE tensor_dev_missions SET status='succeeded',result=:r WHERE id=:id"),
        {'id':mid,'r':json.dumps({'continuation':{'action':'continue','retry_after_seconds':600,'reason':'HTTP 429'}})})
    row=call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]
    assert row['action']=='wait' and row['retry_after_seconds']==600
    assert call(factory,'POST','/tensor/factory/objectives/tick').json()['items']==[]
    with factory['engine'].begin() as db:db.execute(text("UPDATE factory_research_objectives SET next_attempt_at=now() WHERE id=:id"),{'id':oid})
    row=call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]
    assert row['action']=='continue' and row['next_mission_id']!=mid


def test_continuous_policy_uses_resources_instead_of_completed_cycle_count(factory,monkeypatch):
    oid,mid,_=setup(factory,monkeypatch)
    policy={'max_wall_seconds_per_day':3600}
    monkeypatch.setattr(factory_objectives,'runtime_policy',lambda package_id:policy)
    for _ in range(9):
        r=call(factory,'POST','/tensor/factory/objectives/tick');assert r.status_code==200,r.text
        mid=r.json()['items'][0]['next_mission_id']
        with factory['engine'].begin() as db:
            db.execute(text("UPDATE tensor_dev_missions SET status='succeeded',finished_at=created_at+interval '1 second',result='{}'::jsonb WHERE id=:id"),{'id':mid})
            db.execute(text("UPDATE factory_research_objectives SET next_attempt_at=now() WHERE id=:id"),{'id':oid})
    policy['max_wall_seconds_per_day']=5
    row=call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]
    assert row['state']=='waiting_budget' and row['consumed_wall_seconds']>=9


def test_missing_final_capability_preserves_gap_and_continues_other_work(factory,monkeypatch):
    oid,mid,_=setup(factory,monkeypatch)
    with factory['engine'].begin() as db:db.execute(text("UPDATE tensor_dev_missions SET status='succeeded',result=:r WHERE id=:id"),
        {'id':mid,'r':json.dumps({'continuation':{'action':'capability-blocked','reason':'Final reference evaluator unavailable; numerical subgoal remains.'}})})
    row=call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]
    child=call(factory,'GET',f"/tensor/missions/{row['next_mission_id']}").json()
    assert row['action']=='continue'
    assert json.loads(child['goal'])['previous_capability_gap']['reason'].startswith('Final reference')


def test_operator_unmetered_policy_has_no_daily_cycle_or_time_cutoff(factory,monkeypatch):
    oid,mid,_=setup(factory,monkeypatch)
    monkeypatch.setattr(factory_objectives,'runtime_policy',lambda pid:{'max_wall_seconds_per_day':None,'max_tool_calls':2000,'mission_wall_seconds':86400,'max_tokens':50000000})
    with factory['engine'].begin() as db:
        db.execute(text("UPDATE factory_research_objectives SET cycles=100,next_attempt_at=now() WHERE id=:id"),{'id':oid})
    result=call(factory,'POST','/tensor/factory/objectives/tick').json()['items'][0]
    assert result['action']=='continue'
    mission=call(factory,'GET',f"/tensor/missions/{result['next_mission_id']}").json()
    assert mission['budget']=={'max_tool_calls':2000,'max_wall_seconds':86400,'max_tokens':50000000}
