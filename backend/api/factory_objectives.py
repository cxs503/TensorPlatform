"""Generic durable objectives; domain work and qualification stay in adapters."""
import json
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import require_auth, require_role
from api.domain.tensor_common import append_event, resolved_org
from api.tensor_missions import _load_mission
from database.config import get_db
from services.factory_profile import get_factory_profile
from services.mission_acceptance import acceptance_criteria_sha256

router = APIRouter(prefix='/tensor/factory/objectives', tags=['factory-objectives'])
ROOT = Path(__file__).resolve().parents[2]


def packages():
    path = Path(os.getenv('TP_RESEARCH_WORK_PACKAGES_CONFIG', ROOT/'config/research-work-packages.v1.json'))
    if not path.is_file(): raise HTTPException(503, 'research work-package adapter is not configured')
    data = json.loads(path.read_text())
    if data['schema'] != 'research-work-packages/v1': raise HTTPException(503, 'unknown work package registry')
    return data['packages']


def runtime_policy(package_id):
    path=Path(os.getenv('TP_RESEARCH_RUNTIME_POLICY_CONFIG', ROOT/'config/research-runtime-policy.v1.json'))
    if not path.exists():return {}
    data=json.loads(path.read_text())
    if data.get('schema')!='research-runtime-policy/v1':raise HTTPException(503,'unknown runtime policy')
    return data.get('packages',{}).get(package_id,{})


class Enroll(BaseModel):
    root_mission_id: int = Field(ge=1)
    package_id: str = Field(pattern=r'^[a-z0-9-]{1,80}$')


@router.get('')
def listing(db: Session = Depends(get_db), user=Depends(require_auth)):
    rows = db.execute(text('''SELECT o.*,m.model,m.claimed_by,m.agent_session_id,
        c.status AS current_task_status,c.report_id
        FROM factory_research_objectives o
        JOIN tensor_dev_missions m ON m.id=o.root_mission_id
        LEFT JOIN tensor_dev_missions c ON c.id=o.current_mission_id
        WHERE o.organization_id=:org ORDER BY o.id'''), {'org': resolved_org(None,user,db)}).mappings().all()
    return {'items': [dict(r) for r in rows]}


@router.post('', dependencies=[Depends(require_role('ADMIN'))])
def enroll(body: Enroll, db: Session = Depends(get_db), user=Depends(require_auth)):
    root = _load_mission(db, body.root_mission_id, user, lock=True)
    registry=packages()
    if body.package_id not in registry: raise HTTPException(422, 'unregistered work package')
    if root['repo'] != registry[body.package_id]['project']: raise HTTPException(422, 'work package repository mismatch')
    if root['status'] in ('stopped','revoked','orphan'): raise HTTPException(409, 'owner stop or revocation must not be resumed')
    if not root['agent_session_id']: raise HTTPException(422, 'objective needs an assigned resident')
    oid = db.execute(text('''INSERT INTO factory_research_objectives
        (organization_id,root_mission_id,package_id,current_mission_id)
        VALUES (:org,:mid,:pid,:mid)
        ON CONFLICT (organization_id,root_mission_id,package_id) DO UPDATE
        SET root_mission_id=EXCLUDED.root_mission_id RETURNING id'''),
        {'org': root['organization_id'],'mid':root['id'],'pid':body.package_id}).scalar()
    db.commit();return {'id':oid,'root_mission_id':root['id']}


class Control(BaseModel):
    enabled: bool


@router.post('/{objective_id}/control', dependencies=[Depends(require_role('ADMIN'))])
def control(objective_id: int, body: Control, db: Session=Depends(get_db), user=Depends(require_auth)):
    row = db.execute(text("""UPDATE factory_research_objectives SET state=:st,next_attempt_at=now(),updated_at=now(),
        last_decision=CASE WHEN :enabled THEN '{}'::jsonb ELSE last_decision END
        WHERE id=:id AND organization_id=:org AND state!='resolved' RETURNING id"""),
        {'st':'active' if body.enabled else 'stopped','enabled':body.enabled,
         'id':objective_id,'org':resolved_org(None,user,db)}).first()
    if not row: raise HTTPException(404, 'objective not found or already resolved')
    db.commit();return {'id':objective_id,'state':'active' if body.enabled else 'stopped'}


@router.post('/tick', dependencies=[Depends(require_role('ADMIN'))])
def tick(db: Session=Depends(get_db), user=Depends(require_auth)):
    org = resolved_org(None,user,db); registry=packages();actions=[]
    # One transaction serializes each objective and task enqueue. No external calls.
    rows=db.execute(text("""SELECT * FROM factory_research_objectives
        WHERE organization_id=:org AND state IN ('active','waiting_budget')
        AND next_attempt_at<=now() ORDER BY id FOR UPDATE SKIP LOCKED"""),{'org':org}).mappings().all()
    for obj in rows:
        root=_load_mission(db,obj['root_mission_id'],user)
        from api.objective_coordination import ensure_plan_review
        ensure_plan_review(db,{**obj,'owner_session_id':root['agent_session_id']})
        current=_load_mission(db,obj['current_mission_id'],user) if obj['current_mission_id'] else root
        if current['status'] in ('queued','claimed','running','awaiting_acceptance','awaiting_pr_merge'):continue
        result=current['result'] or {}; continuation=result.get('continuation') or {}
        previous_decision=obj.get('last_decision') or {}
        no_progress_cycles=int(previous_decision.get('no_progress_cycles',0))
        lost_execution_cycles=int(previous_decision.get('lost_execution_cycles',0))
        checks=((result.get('evidence') or {}).get('checks') or {})
        independent=checks.get('independent_reruns') or {}
        if independent.get('substantive_progress') is True:
            no_progress_cycles=0
            lost_execution_cycles=0
        action=continuation.get('action')
        # Migrate old cycle receipts in place: before substantive_progress was
        # required, the worker could mark a saved inference-failure journal as
        # "continue" even though no command ran and no test passed.
        legacy_no_progress=(action=='continue'
            and independent.get('commands_completed')==0
            and independent.get('tests_passed') is False
            and independent.get('goal_complete') is False)
        failure_action=('legacy-no-progress' if legacy_no_progress else action)
        execution_lost=(current['status']=='failed' and
                        (current.get('fail_stage')=='agent_lost' or result.get('stop_condition')=='agent_lost') and
                        independent.get('substantive_progress') is not True)
        if execution_lost and previous_decision.get('backoff_for_mission')!=current['id']:
            lost_execution_cycles+=1
            if lost_execution_cycles>=3:
                decision={'action':'blocked','reason':'连续三次执行进程失联；自动派单已暂停，需检查 worker/心跳后重启目标。',
                          'failure_kind':'agent-lost','lost_execution_cycles':lost_execution_cycles,
                          'no_progress_cycles':no_progress_cycles,'last_mission_id':current['id']}
                db.execute(text("UPDATE factory_research_objectives SET state='blocked',last_decision=CAST(:d AS jsonb),updated_at=now() WHERE id=:id"),
                           {'d':json.dumps(decision,ensure_ascii=False),'id':obj['id']})
                actions.append({'objective_id':obj['id'],'state':'blocked',**decision});continue
            delay=300 if lost_execution_cycles==1 else 900
            decision={'action':'wait','reason':'执行进程心跳失联，本轮结果不完整；退避后从持久工作区恢复。',
                      'failure_kind':'agent-lost','lost_execution_cycles':lost_execution_cycles,
                      'no_progress_cycles':no_progress_cycles,'backoff_for_mission':current['id'],
                      'retry_after_seconds':delay}
            db.execute(text("UPDATE factory_research_objectives SET next_attempt_at=now()+make_interval(secs=>:delay),last_decision=CAST(:d AS jsonb),updated_at=now() WHERE id=:id"),
                       {'delay':delay,'d':json.dumps(decision,ensure_ascii=False),'id':obj['id']})
            actions.append({'objective_id':obj['id'],**decision});continue
        delay=continuation.get('retry_after_seconds',0)
        if (current['status'] in ('succeeded','failed')
                and failure_action in ('provider-failure','no-progress','legacy-no-progress')
                and previous_decision.get('backoff_for_mission')!=current['id']):
            no_progress_cycles+=1
            failure=failure_action
            if no_progress_cycles>=3:
                state='blocked'
                decision={'action':'blocked','reason':'连续三轮没有代码变化或登记实验；自动派单已暂停，模型/执行能力恢复后可人工重启。',
                          'failure_kind':failure,'no_progress_cycles':no_progress_cycles,
                          'lost_execution_cycles':lost_execution_cycles,
                          'last_mission_id':current['id']}
            else:
                delay=300 if no_progress_cycles==1 else 900
                decision={'action':'wait','reason':'本轮无实质执行证据；退避后再尝试，未产生完成进展。',
                          'failure_kind':failure,'no_progress_cycles':no_progress_cycles,
                          'lost_execution_cycles':lost_execution_cycles,
                          'backoff_for_mission':current['id'],'retry_after_seconds':delay}
                db.execute(text("""UPDATE factory_research_objectives SET next_attempt_at=now()+make_interval(secs=>:delay),
                    last_decision=CAST(:d AS jsonb),updated_at=now() WHERE id=:id"""),
                    {'delay':delay,'d':json.dumps(decision,ensure_ascii=False),'id':obj['id']})
                actions.append({'objective_id':obj['id'],**decision});continue
            db.execute(text('''UPDATE factory_research_objectives SET state=:state,
                last_decision=CAST(:decision AS jsonb),updated_at=now() WHERE id=:id'''),
                {'state':state,'decision':json.dumps(decision,ensure_ascii=False),'id':obj['id']})
            actions.append({'objective_id':obj['id'],'state':state,**decision});continue
        # A missing final evaluator does not erase independently executable subgoals.
        # The next work package carries the capability gap forward for coordination.
        if current['status'] in ('succeeded','failed') and continuation.get('action')=='continue' and type(delay) is int and delay>0 and (obj['last_decision'] or {}).get('backoff_for_mission')!=current['id']:
            decision={'action':'wait','reason':continuation.get('reason','bounded retry backoff'),
                      'backoff_for_mission':current['id'],'retry_after_seconds':min(3600,delay),
                      'no_progress_cycles':no_progress_cycles,
                      'lost_execution_cycles':lost_execution_cycles}
            db.execute(text("UPDATE factory_research_objectives SET next_attempt_at=now()+make_interval(secs=>:delay),last_decision=CAST(:d AS jsonb),updated_at=now() WHERE id=:id"),{'delay':min(3600,delay),'d':json.dumps(decision),'id':obj['id']})
            actions.append({'objective_id':obj['id'],**decision});continue

        if current['status'] in ('stopped','revoked','orphan') or root['status'] in ('stopped','revoked','orphan'):
            state='stopped';decision={'reason':'explicit stop or revocation; no automatic restart'}
        elif current['status']=='succeeded' and continuation.get('action')=='goal-complete' and continuation.get('mechanically_verified') is True:
            # Only worker evaluator output is accepted, not task success alone.
            # The receipt is bound to the immutable archived artifact by the reviewer.
            state='resolved';decision={'reason':'goal evaluator satisfied; independent delivery review accepted'}
        else:
            spec=registry.get(obj['package_id'])
            if spec is None: state='blocked';decision={'reason':'registered capability unavailable'}
            else:
                enabled=db.execute(text('''SELECT enabled FROM factory_resident_workers
                    WHERE agent_session_id=:sid AND organization_id=:org'''),{'sid':str(root['agent_session_id']),'org':org}).scalar()
                if not enabled:continue
                count=db.execute(text('''SELECT count(*) FROM tensor_dev_missions
                    WHERE organization_id=:org AND task_key LIKE :prefix
                    AND created_at>now()-interval '24 hours' '''),
                    {'org':org,'prefix':f'research-work-v1:{obj["id"]}:%'}).scalar()
                policy=runtime_policy(obj['package_id'])
                usage=db.execute(text('''SELECT COALESCE(sum(LEAST(
                    GREATEST(EXTRACT(EPOCH FROM (COALESCE(finished_at,now())-created_at)),0),
                    COALESCE((budget->>'max_wall_seconds')::numeric,5400))),0)
                    FROM tensor_dev_missions WHERE organization_id=:org AND task_key LIKE :prefix
                    AND created_at>now()-interval '24 hours' '''),
                    {'org':org,'prefix':f'research-work-v1:{obj["id"]}:%'}).scalar()
                limit=policy.get('max_wall_seconds_per_day')
                exhausted=(limit is not None and float(usage)>=limit) if policy else count>=spec['daily_mission_limit']
                if exhausted:
                    state='waiting_budget';decision={'reason':'滚动资源预算等待恢复；目标未解决，将自动接续','consumed_wall_seconds':float(usage),'limit_wall_seconds':policy.get('max_wall_seconds_per_day'),'legacy_cycle_limit':None if policy else spec['daily_mission_limit'],'no_progress_cycles':no_progress_cycles,'lost_execution_cycles':lost_execution_cycles}
                    db.execute(text("UPDATE factory_research_objectives SET next_attempt_at=now()+interval '1 hour' WHERE id=:id"),{'id':obj['id']})
                else:
                    n=obj['cycles']+1; key=f'research-work-v1:{obj["id"]}:{n}'
                    task={'schema':'research-work-package/v1','package_id':obj['package_id'],'objective_id':obj['id'],
                        'objective':spec['goal_description'],'previous_mission_id':current['id'],
                        'coordination_contract':'objective-coordination/v1',
                        'coordination_path':f'/tensor/factory/coordination/{obj["id"]}',
                        'plan_revision':obj.get('plan_revision',0),
                        'previous_capability_gap':continuation if continuation.get('action')=='capability-blocked' else None,
                        'previous_failure':{k:result[k] for k in ('error_class','safe_reason','headline') if k in result},
                        'instruction':'你负责自主研究与开发；读取持久工作区、诊断、提出假设、修改源码、实测并决定下一步。不可把任务交付成功当作目标已解决。预算到期须保存检查点，后续任务自动接续。记录最终验收能力缺口时，继续推进尚未完成且可执行的子目标，不可把缺少最终验收器当作停止所有实现与实验的理由。'}
                    criteria=[{'criterion_id':'substantive-progress',
                        'evidence_pointer':'/checks/independent_reruns/substantive_progress','expected':True,
                        'statement':'本轮必须有源码哈希变化或至少一条登记实验执行回执；只保存研究记录、推理失败或无效重试不构成完成。长期目标只能依据固定评估器结果关闭。'}]
                    budget={'max_tool_calls':policy.get('max_tool_calls',spec['max_steps']),'max_wall_seconds':policy.get('mission_wall_seconds',spec['mission_wall_seconds']),'max_tokens':policy.get('max_tokens',300000)}
                    sid=db.execute(text("""INSERT INTO tensor_agent_sessions
                        (organization_id,agent_name,status,budget,started_by)
                        VALUES (:org,'autonomous-research','active',CAST(:budget AS jsonb),:uid) RETURNING id"""),
                        {'org':org,'budget':json.dumps(budget),'uid':user['id']}).scalar()
                    mid=db.execute(text('''INSERT INTO tensor_dev_missions
                        (organization_id,goal,repo,base_ref,budget,runner,origin,model,created_by,
                         worker_role,agent_session_id,task_key,parent_mission_id,session_id,
                         acceptance_criteria,acceptance_criteria_sha256,acceptance_criteria_frozen_at,acceptance_criteria_freeze_source)
                        VALUES (:org,:goal,:repo,:ref,CAST(:budget AS jsonb),'native','agent',:model,:uid,
                         :role,:agent,:key,:parent,:sid,CAST(:criteria AS jsonb),:digest,now(),'mission_created') RETURNING id'''),
                        {'org':org,'goal':json.dumps(task,ensure_ascii=False),'repo':spec['project'],'ref':root['base_ref'],
                         'budget':json.dumps(budget),'model':root['model'],'uid':user['id'],'role':root['worker_role'],
                         'agent':str(root['agent_session_id']),'key':key,'parent':current['id'],'sid':sid,
                         'criteria':json.dumps(criteria),'digest':acceptance_criteria_sha256(criteria)}).scalar()
                    append_event(db,sid,'plan',{'mission_id':mid,'objective_id':obj['id'],'previous_mission_id':current['id'],'mode':'autonomous-source-research'})
                    decision={'action':'continue','reason':'goal unresolved; autonomous next cycle queued','next_mission_id':mid,
                              'previous_mission_id':current['id'],'no_progress_cycles':no_progress_cycles,
                              'lost_execution_cycles':lost_execution_cycles}
                    db.execute(text("""UPDATE factory_research_objectives SET current_mission_id=:mid,cycles=:n,
                        state='active',last_decision=CAST(:d AS jsonb),next_attempt_at=now()+interval '60 seconds',updated_at=now() WHERE id=:id"""),
                        {'mid':mid,'n':n,'d':json.dumps(decision),'id':obj['id']})
                    actions.append({'objective_id':obj['id'],**decision});continue
        db.execute(text('''UPDATE factory_research_objectives SET state=:state,
            last_decision=CAST(:decision AS jsonb),updated_at=now() WHERE id=:id'''),
            {'state':state,'decision':json.dumps(decision),'id':obj['id']})
        actions.append({'objective_id':obj['id'],'state':state,**decision})
    db.commit();return {'items':actions}
