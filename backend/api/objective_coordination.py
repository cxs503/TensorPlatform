"""Versioned, tenant-scoped plans and peer work on existing durable objectives."""
import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import require_auth
from api.domain.tensor_common import resolved_org
from api.factory_residents import load as load_resident
from database.config import get_db

router = APIRouter(prefix='/tensor/factory/coordination', tags=['objective-coordination'])


def objective(db, oid, user, lock=False):
    row=db.execute(text('''SELECT o.*,m.agent_session_id AS owner_session_id
        FROM factory_research_objectives o JOIN tensor_dev_missions m ON m.id=o.root_mission_id
        WHERE o.id=:id AND o.organization_id=:org''' + (' FOR UPDATE OF o' if lock else '')),
        {'id':oid,'org':resolved_org(None,user,db)}).mappings().first()
    if not row:raise HTTPException(404,'objective not found')
    return dict(row)


def actor(db, sid, user):
    resident=load_resident(db,sid,user,owner=True)
    if not resident['enabled']:raise HTTPException(409,'resident disabled')
    return str(sid)


def active(obj):
    if obj['state'] not in ('active','waiting_budget'):
        raise HTTPException(409,'objective stopped, resolved or blocked')


def ensure_plan_review(db, obj):
    """One outstanding independent challenge per objective, deduplicated by content.

    Request creation is part of publishing a shared plan, not a scientific pass.
    Same-content periodic reviews do not manufacture new peer jobs.
    """
    if not obj.get('plan_revision') or not obj.get('plan'):return
    pending=db.execute(text("""SELECT id FROM factory_objective_peer_work
        WHERE objective_id=:id AND question LIKE '[plan-review]%%'
        AND status IN ('open','working','submitted') LIMIT 1"""),{'id':obj['id']}).scalar()
    if pending:return
    content={k:v for k,v in obj['plan'].items() if k!='considered_work_ids'}
    key=str(uuid.uuid5(uuid.NAMESPACE_URL,'objective-plan:'+str(obj['id'])+':'+json.dumps(content,sort_keys=True,ensure_ascii=False)))
    db.execute(text('''INSERT INTO factory_objective_peer_work
        (objective_id,client_key,requester_session_id,question,expected_evidence,source_refs)
        VALUES (:id,:key,:sid,:q,:e,CAST(:refs AS jsonb))
        ON CONFLICT(objective_id,client_key) DO NOTHING'''),
        {'id':obj['id'],'key':key,'sid':str(obj['owner_session_id']),
         'q':f'[plan-review] Independently challenge objective {obj["id"]} plan revision {obj["plan_revision"]}. Check whether its next action can change an important decision, whether assumptions/evidence and actual execution path support it, whether alternatives are real, and whether it preserves independent acceptance. Read the exact historical revision; do not just echo other reviews.',
         'e':'Submit concrete supporting or contrary evidence and a bounded recommendation. State what you actually checked and what remains unverified. Reuse existing results when sufficient; do not manufacture experiments or approve scientific success. Link the exact plan revision and any independently checked sources.',
         'refs':json.dumps([f'objective:{obj["id"]}:plan:{obj["plan_revision"]}'])})


def snapshot(db, obj):
    work=[dict(r) for r in db.execute(text('''SELECT *,
        (status='working' AND lease_until<=now()) AS lease_expired
        FROM factory_objective_peer_work WHERE objective_id=:id ORDER BY id DESC LIMIT 50'''),
        {'id':obj['id']}).mappings()]
    unseen=any(w['status'] in ('submitted','accepted') and w['id'] not in obj['plan'].get('considered_work_ids',[]) for w in work)
    reviewed_at=db.execute(text('SELECT created_at FROM factory_objective_plan_revisions WHERE objective_id=:id AND revision=:r'),{'id':obj['id'],'r':obj['plan_revision']}).scalar()
    aged=reviewed_at is not None and (datetime.now(timezone.utc)-reviewed_at).total_seconds()>=3600
    due=not obj['plan_revision'] or obj['cycles']-obj['plan_reviewed_cycle']>=3 or unseen or aged
    return {'schema':'objective-coordination/v1',**obj,'work':work,'review_due':due,
            'meaning':'Plans and submissions are agent claims; acceptance is coordination only, never scientific qualification.'}


@router.get('')
def listing(db:Session=Depends(get_db),user=Depends(require_auth)):
    rows=db.execute(text("SELECT id FROM factory_research_objectives WHERE organization_id=:org AND state IN ('active','waiting_budget') ORDER BY id"),{'org':resolved_org(None,user,db)}).scalars()
    return {'items':[snapshot(db,objective(db,oid,user)) for oid in rows]}


@router.get('/{oid}')
def read(oid:int,db:Session=Depends(get_db),user=Depends(require_auth)):
    return snapshot(db,objective(db,oid,user))


@router.get('/{oid}/history')
def history(oid:int,after:int=0,db:Session=Depends(get_db),user=Depends(require_auth)):
    objective(db,oid,user)
    rows=db.execute(text('SELECT * FROM factory_objective_plan_revisions WHERE objective_id=:id AND revision>:after ORDER BY revision LIMIT 20'),{'id':oid,'after':max(0,after)}).mappings().all()
    return {'items':[dict(r) for r in rows],'next_after':rows[-1]['revision'] if rows else after}


class Plan(BaseModel):
    author_session_id:uuid.UUID
    expected_revision:int=Field(ge=0)
    approach:str=Field(min_length=10,max_length=4000)
    main_unknowns:list[str]=Field(min_length=1,max_length=12)
    alternatives:list[str]=Field(min_length=1,max_length=12)
    milestones:list[str]=Field(min_length=1,max_length=12)
    next_action:str=Field(min_length=10,max_length=3000)
    stop_conditions:list[str]=Field(min_length=1,max_length=12)
    evidence_refs:list[str]=Field(default_factory=list,max_length=30)
    considered_work_ids:list[int]=Field(default_factory=list,max_length=50)


@router.put('/{oid}/plan')
def write_plan(oid:int,body:Plan,db:Session=Depends(get_db),user=Depends(require_auth)):
    obj=objective(db,oid,user,True);active(obj);sid=actor(db,body.author_session_id,user)
    if sid!=str(obj['owner_session_id']):raise HTTPException(403,'only objective owner revises plan; peers submit challenges')
    if body.expected_revision!=obj['plan_revision']:raise HTTPException(409,'plan revision changed; reread before updating')
    for wid in body.considered_work_ids:
        if not db.execute(text('SELECT id FROM factory_objective_peer_work WHERE id=:wid AND objective_id=:oid'),{'wid':wid,'oid':oid}).scalar():
            raise HTTPException(422,'considered work must belong to objective')
    doc=body.model_dump(mode='json',exclude={'author_session_id','expected_revision'})
    if len(json.dumps(doc))>30000:raise HTTPException(422,'plan too large')
    revision=obj['plan_revision']+1
    db.execute(text('INSERT INTO factory_objective_plan_revisions (objective_id,revision,author_session_id,document) VALUES (:id,:r,:sid,CAST(:doc AS jsonb))'),{'id':oid,'r':revision,'sid':sid,'doc':json.dumps(doc)})
    db.execute(text('UPDATE factory_research_objectives SET plan_revision=:r,plan=CAST(:doc AS jsonb),plan_reviewed_cycle=cycles,updated_at=now() WHERE id=:id'),{'id':oid,'r':revision,'doc':json.dumps(doc)})
    ensure_plan_review(db,{**obj,'plan_revision':revision,'plan':doc})
    db.commit();return snapshot(db,objective(db,oid,user))


class Request(BaseModel):
    author_session_id:uuid.UUID
    recipient_session_id:uuid.UUID|None=None
    client_key:uuid.UUID
    question:str=Field(min_length=10,max_length=3000)
    expected_evidence:str=Field(min_length=10,max_length=3000)
    source_refs:list[str]=Field(default_factory=list,max_length=20)


@router.post('/{oid}/work')
def request_work(oid:int,body:Request,db:Session=Depends(get_db),user=Depends(require_auth)):
    obj=objective(db,oid,user,True);active(obj);sid=actor(db,body.author_session_id,user)
    if body.recipient_session_id:
        load_resident(db,body.recipient_session_id,user)
        if str(body.recipient_session_id)==sid:raise HTTPException(422,'peer work requires another session')
    values={'oid':oid,'key':str(body.client_key),'sid':sid,'recipient':str(body.recipient_session_id) if body.recipient_session_id else None,
            'q':body.question,'e':body.expected_evidence,'refs':json.dumps(body.source_refs)}
    row=db.execute(text('''INSERT INTO factory_objective_peer_work
        (objective_id,client_key,requester_session_id,recipient_session_id,question,expected_evidence,source_refs)
        VALUES (:oid,:key,:sid,:recipient,:q,:e,CAST(:refs AS jsonb))
        ON CONFLICT(objective_id,client_key) DO NOTHING RETURNING *'''),values).mappings().first()
    if row is None:
        row=db.execute(text('SELECT * FROM factory_objective_peer_work WHERE objective_id=:oid AND client_key=:key'),values).mappings().one()
        if any((str(row[k]) if row[k] is not None else None)!=values[v] for k,v in [('requester_session_id','sid'),('recipient_session_id','recipient'),('question','q'),('expected_evidence','e')]) or row['source_refs']!=body.source_refs:
            raise HTTPException(409,'request key reused with different content')
    db.commit();return dict(row)


class WorkAction(BaseModel):
    author_session_id:uuid.UUID
    action:Literal['claim','renew','submit','accept','reopen','cancel']
    summary:str=Field(default='',max_length=4000)
    evidence_refs:list[str]=Field(default_factory=list,max_length=30)


@router.post('/{oid}/work/{wid}')
def work_action(oid:int,wid:int,body:WorkAction,db:Session=Depends(get_db),user=Depends(require_auth)):
    obj=objective(db,oid,user,True);active(obj);sid=actor(db,body.author_session_id,user)
    row=db.execute(text('''SELECT *,lease_until>now() AS lease_live FROM factory_objective_peer_work
        WHERE objective_id=:oid AND id=:id FOR UPDATE'''),{'oid':oid,'id':wid}).mappings().first()
    if not row:raise HTTPException(404,'peer work not found')
    action=body.action;status=row['status'];claimant=str(row['claimant_session_id']);requester=str(row['requester_session_id'])
    if action=='claim':
        if sid==requester:raise HTTPException(403,'requester cannot independently perform own peer work')
        if row['recipient_session_id'] and sid!=str(row['recipient_session_id']):raise HTTPException(403,'request addressed to another session')
        if not (status=='open' or status=='working' and not row['lease_live']):raise HTTPException(409,'work not claimable')
        status='working';claimant=sid
    elif action in ('renew','submit'):
        if status!='working' or claimant!=sid or not row['lease_live']:raise HTTPException(409,'live owned lease required')
        if action=='submit':
            if not body.summary.strip() or not body.evidence_refs:raise HTTPException(422,'submission needs result and evidence references')
            status='submitted'
    else:
        if sid not in (requester,str(obj['owner_session_id'])) or sid==claimant:raise HTTPException(403,'independent requester/owner review required')
        if not body.summary.strip():raise HTTPException(422,'review decision needs reason')
        if action in ('accept','reopen') and status!='submitted':raise HTTPException(409,'review requires submitted work')
        if action=='cancel' and status=='accepted':raise HTTPException(409,'accepted evidence remains immutable')
        status={'accept':'accepted','reopen':'open','cancel':'cancelled'}[action]
    event={'actor':sid,'action':action,'summary':body.summary,'evidence_refs':body.evidence_refs,'at':datetime.now(timezone.utc).isoformat()}
    submission={'summary':body.summary,'evidence_refs':body.evidence_refs,'producer_session_id':sid} if action=='submit' else row['submission']
    db.execute(text('''UPDATE factory_objective_peer_work SET status=:status,claimant_session_id=:claimant,
        lease_until=CASE WHEN :working THEN now()+interval '30 minutes' ELSE NULL END,
        submission=CAST(:sub AS jsonb),history=history||CAST(:event AS jsonb),updated_at=now() WHERE id=:id'''),
        {'status':status,'claimant':claimant if claimant!='None' else None,'working':status=='working','sub':json.dumps(submission),'event':json.dumps([event]),'id':wid})
    db.commit();return dict(db.execute(text('SELECT * FROM factory_objective_peer_work WHERE id=:id'),{'id':wid}).mappings().one())
