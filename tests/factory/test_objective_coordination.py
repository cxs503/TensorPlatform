import json
import uuid
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/factory'))

from sqlalchemy import text

from test_research_objectives import setup, call
from test_resident_sessions import create

BASE='/tensor/factory/coordination'


def plan(sid, revision=0):
    return {'author_session_id':sid,'expected_revision':revision,
            'approach':'Compare two independently justified alternatives.',
            'main_unknowns':['Why the previous approach failed'],
            'alternatives':['Different implementation','Measurement error'],
            'milestones':['Discriminate the cause','Verify the selected repair'],
            'next_action':'Run a fixed-input comparison before modifying the implementation.',
            'stop_conditions':['Neither outcome changes the next decision'],
            'evidence_refs':['mission:failure']}


def request(sid, **extra):
    return {'author_session_id':sid,'client_key':str(uuid.uuid4()),
            'question':'Independently challenge this failure explanation.',
            'expected_evidence':'A reproducible counterexample or an evidence-limited result.',**extra}


def test_plan_revision_tenant_owner_and_automatic_review(factory,monkeypatch):
    oid,mid,sid=setup(factory,monkeypatch)
    assert call(factory,'GET',f'{BASE}/{oid}').json()['review_due']
    assert call(factory,'PUT',f'{BASE}/{oid}/plan',3,json=plan(sid)).status_code==200
    assert not call(factory,'GET',f'{BASE}/{oid}').json()['review_due']
    work=call(factory,'GET',f'{BASE}/{oid}').json()['work']
    assert len(work)==1 and work[0]['question'].startswith('[plan-review]')
    assert call(factory,'PUT',f'{BASE}/{oid}/plan',3,json=plan(sid)).status_code==409
    assert call(factory,'GET',f'{BASE}/{oid}',7).status_code==404
    peer=create(factory,'peer-plan',uid=4)
    assert call(factory,'PUT',f'{BASE}/{oid}/plan',4,json=plan(peer,1)).status_code==403
    with factory['engine'].begin() as db:
        db.execute(text('UPDATE factory_research_objectives SET cycles=cycles+3 WHERE id=:id'),{'id':oid})
    assert call(factory,'GET',f'{BASE}/{oid}').json()['review_due']
    assert call(factory,'PUT',f'{BASE}/{oid}/plan',3,json=plan(sid,1)).status_code==200
    assert len(call(factory,'GET',f'{BASE}/{oid}').json()['work'])==1
    with factory['engine'].connect() as db:
        assert db.execute(text('SELECT count(*) FROM factory_objective_plan_revisions')).scalar()==2
    assert len(call(factory,'GET',f'{BASE}/{oid}/history',3).json()['items'])==2
    assert call(factory,'GET',f'{BASE}/{oid}/history',7).status_code==404
    with factory['engine'].begin() as db:
        db.execute(text("UPDATE factory_objective_plan_revisions SET created_at=now()-interval '2 hours' WHERE objective_id=:id"),{'id':oid})
    assert call(factory,'GET',f'{BASE}/{oid}').json()['review_due']


def test_peer_claim_submit_independent_review_and_stop(factory,monkeypatch):
    oid,mid,sid=setup(factory,monkeypatch);peer=create(factory,'peer-work',uid=4)
    call(factory,'PUT',f'{BASE}/{oid}/plan',3,json=plan(sid))
    body=request(sid)
    r=call(factory,'POST',f'{BASE}/{oid}/work',3,json=body);assert r.status_code==200,r.text
    wid=r.json()['id'];path=f'{BASE}/{oid}/work/{wid}'
    assert call(factory,'POST',f'{BASE}/{oid}/work',3,json=body).json()['id']==wid
    assert call(factory,'POST',f'{BASE}/{oid}/work',3,json={**body,'question':'A different question under the same key.'}).status_code==409
    assert call(factory,'POST',path,3,json={'author_session_id':sid,'action':'claim'}).status_code==403
    assert call(factory,'POST',path,4,json={'author_session_id':peer,'action':'claim'}).status_code==200
    assert call(factory,'POST',path,4,json={'author_session_id':peer,'action':'claim'}).status_code==409
    assert call(factory,'POST',path,4,json={'author_session_id':peer,'action':'submit','summary':'claimed completion'}).status_code==422
    assert call(factory,'POST',path,4,json={'author_session_id':peer,'action':'submit','summary':'Counterexample reproduced, limited to fixed input.','evidence_refs':['artifact:real-result']}).status_code==200
    assert call(factory,'GET',f'{BASE}/{oid}').json()['review_due']
    assert call(factory,'POST',path,4,json={'author_session_id':peer,'action':'accept','summary':'self approval'}).status_code==403
    assert call(factory,'POST',path,3,json={'author_session_id':sid,'action':'accept','summary':'Checked the counterexample; revise the plan.'}).json()['status']=='accepted'
    with factory['engine'].connect() as db:
        assert db.execute(text('SELECT state FROM factory_research_objectives WHERE id=:id'),{'id':oid}).scalar()=='active'
        assert len(db.execute(text('SELECT history FROM factory_objective_peer_work WHERE id=:id'),{'id':wid}).scalar())==3
    with factory['engine'].begin() as db:db.execute(text("UPDATE factory_research_objectives SET state='stopped' WHERE id=:id"),{'id':oid})
    assert call(factory,'POST',f'{BASE}/{oid}/work',3,json=request(sid)).status_code==409


def test_expired_claim_can_be_recovered_without_losing_old_evidence(factory,monkeypatch):
    oid,mid,sid=setup(factory,monkeypatch);peer=create(factory,'peer-expired',uid=4);other=create(factory,'peer-recovery',uid=3)
    wid=call(factory,'POST',f'{BASE}/{oid}/work',3,json=request(sid)).json()['id'];path=f'{BASE}/{oid}/work/{wid}'
    call(factory,'POST',path,4,json={'author_session_id':peer,'action':'claim'})
    with factory['engine'].begin() as db:db.execute(text("UPDATE factory_objective_peer_work SET lease_until=now()-interval '1 second' WHERE id=:id"),{'id':wid})
    assert call(factory,'POST',path,4,json={'author_session_id':peer,'action':'submit','summary':'late','evidence_refs':['a']}).status_code==409
    assert call(factory,'POST',path,3,json={'author_session_id':other,'action':'claim'}).status_code==200
    assert call(factory,'POST',path,3,json={'author_session_id':other,'action':'renew'}).status_code==200
    assert call(factory,'POST',path,7,json={'author_session_id':other,'action':'renew'}).status_code==404


def test_peer_failure_leaves_messages_pending_for_retry(tmp_path,monkeypatch):
    import peer_discussion
    class API:
        def call(self,*args):return {'messages':[{'id':1,'author_session_id':None,'recipient_session_id':'peer','body':'review this'}]}
    def fail(*args,**kwargs):raise RuntimeError('provider failure')
    monkeypatch.setattr(peer_discussion,'deliberate',fail)
    result=peer_discussion.converse(API(),{'agent_session_id':'peer','model':'fixture'},tmp_path,tmp_path,fail)
    assert not result['responded']
    folder=tmp_path/'.runtime/sessions/peer'
    assert not (folder/'discussion-cursor.json').exists()
    assert (folder/'discussion-retry.json').exists()
    assert peer_discussion.converse(API(),{'agent_session_id':'peer','model':'fixture'},tmp_path,tmp_path,fail) is None


def test_new_peer_work_wakes_idle_agent_without_message_or_operator(tmp_path,monkeypatch):
    import peer_discussion
    items=[];calls=[]
    class API:
        def call(self,method,path):
            return {'items':items} if path.endswith('/coordination') else {'messages':[]}
    def deliberate(prompt,*args,**kwargs):
        calls.append(prompt)
        return {'data':{'summary':'Checked available work','responded':False}}
    monkeypatch.setattr(peer_discussion,'deliberate',deliberate)
    resident={'agent_session_id':'peer','model':'fixture'}
    peer_discussion.converse(API(),resident,tmp_path,tmp_path,None)
    assert peer_discussion.converse(API(),resident,tmp_path,tmp_path,None) is None
    items.append({'id':1,'owner_session_id':'owner','plan_revision':1,'review_due':False,'work':[
        {'id':3,'requester_session_id':'owner','recipient_session_id':'peer','status':'open','question':'independent counterexample'}]})
    assert peer_discussion.converse(API(),resident,tmp_path,tmp_path,None)['responded'] is False
    assert len(calls)==2 and 'independent counterexample' in calls[-1]
    assert peer_discussion.converse(API(),resident,tmp_path,tmp_path,None) is None
