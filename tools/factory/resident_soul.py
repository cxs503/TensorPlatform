"""Resident adapter for Soul v1. Local persona files are compatibility projections."""
import hashlib
import json
from pathlib import Path
from persona import Persona


def runtime(api, root, sid, model=None):
    if not hasattr(api, '_resident_souls'):
        api._resident_souls = {}
    if str(sid) not in api._resident_souls or (model and api._resident_souls[str(sid)].model != model):
        api._resident_souls[str(sid)] = ResidentSoul(api, root, str(sid))
    return api._resident_souls[str(sid)]


class ResidentSoul:
    def __init__(self, api, root, sid):
        self.api=api
        self.sid=sid
        connected=api.call('POST',f'/tensor/factory/agents/{sid}/soul',{})
        self.model=connected['model']
        self.agent_id=connected['agent_id']; self.session_id=connected['session_id']
        self.version=connected['checkpoint']['version']; self.state=connected['checkpoint']['state']
        self.persona=Persona(Path(root)/'.runtime/sessions'/sid,sid)
        # Recover a bounded working view on a fresh worker filesystem, while
        # keeping the canonical observations and their verification status.
        from working_memory import WorkingMemory
        memory=WorkingMemory(self.persona.folder,sid)
        if not memory.path.exists():
            for row in (self.state.get('working_memory') or {}).get('selected',[]):
                if row.get('owner')!=sid:raise ValueError('checkpoint working memory identity mismatch')
                with memory.path.open('a') as out:out.write(json.dumps(row,ensure_ascii=False)+'\n')
        # Preserve legacy records and provenance, without promoting them to facts.
        if self.persona.memory.exists():
            for line in self.persona.memory.open():
                self.observe(json.loads(line), 'legacy-persona-memory')
        local_profile=self.persona.read()
        profile=self.state.get('persona')
        if profile:
            self.persona.path.write_text(json.dumps(profile,ensure_ascii=False,indent=2))
        else:
            if local_profile['version']==0:
                local_profile=self.persona.update({'self_description':'持久智能体；使用 Soul 稳定身份与有界记忆；模型与分工可变。'})
            self.state['persona']=local_profile
            self.observe({'profile':local_profile},'persona-profile')
            self.checkpoint('ready')
        self.persona.soul=self
        self.prepare('恢复稳定身份、长期目标与已有经验')
        marker=Path(root)/'.runtime/sessions'/sid/'soul-runtime.json'
        marker.write_text(json.dumps({'schema_version':1,'agent_id':self.agent_id,'session_id':self.session_id,
            'checkpoint_version':self.version,'restored':True},indent=2))

    def observe(self, payload, source, task_id=None):
        raw=json.dumps(payload,ensure_ascii=False,sort_keys=True)
        key=source+':'+hashlib.sha256(raw.encode()).hexdigest()
        body={'agent_id':self.agent_id,'session_id':self.session_id,'event_type':'observation',
            'source':source,'payload':payload,'idempotency_key':key,'sensitivity':'private',
            'verification_status':'observed','provenance':{'resident_session_id':self.sid,'adapter':'resident-soul/v1'}}
        if task_id:body['task_id']=task_id
        return self.api.call('POST','/tensor/soul/observe',body)

    def checkpoint(self, phase, **updates):
        state=dict(self.state,phase=phase,**updates)
        response=self.api.call('POST',f'/tensor/soul/sessions/{self.session_id}/checkpoints',
            {'version':self.version+1,'state':state,'state_version':1})
        self.version=response['checkpoint']['version']; self.state=state

    def prepare(self, context):
        return self.api.call('POST','/tensor/soul/prepare',{'session_id':self.session_id,
            'task_context':context[:8000],'max_chars':12000,'recall_limit':10})

    def start_task(self, mission):
        self.api.call('POST',f'/tensor/soul/sessions/{self.session_id}/task',{'task_id':mission['id']})
        self.checkpoint('task-started',task_id=mission['id'])
        return self.prepare(mission['goal'])

    def finish_task(self, mid, headline, phase='delivered'):
        from working_memory import WorkingMemory
        working=WorkingMemory(self.persona.folder,self.sid).context(budget=10000)
        self.observe({'mission_id':mid,'summary':headline,'phase':phase},'resident-task-outcome',mid)
        self.checkpoint(phase,task_id=mid,working_memory=working)

    def handoff(self, payload, mid):
        self.observe(payload,'research-handoff/v1',mid)
        self.api.call('PUT',f'/tensor/soul/sessions/{self.session_id}/plan',
                      {'plan':{'schema':'agent-work-plan/v1','task_id':mid,**payload}})
        self.checkpoint('working-handoff',task_id=mid,handoff=payload)
