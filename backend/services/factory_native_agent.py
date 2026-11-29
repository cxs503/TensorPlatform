"""Persistent tool-enabled resident threads on the existing Codex app server.

Text-only probes/reviewers keep their separate adapter. Resident threads are
owned by one platform session and never resume the operator's interactive chat.
"""
import fcntl
import json
import os
from pathlib import Path
import time

from fastapi import HTTPException
from jsonschema import validate

from services.factory_codex_daemon import Connection
from services.agent_operating_contract import INSTRUCTIONS, VERSION

CONTRACT = '''You are a resident development agent, authorized by the operator to
use native shell, file editing, network and collaboration tools with the host
service user's authority. Do real work and persist evidence. This is a persistent
working session, not a text-only inference probe. Use native tools directly when
helpful; use factory_action for platform identity, discussion, memory and task
operations. The output schema constrains only your final handoff to the outer
runner, not your intermediate tool use. Follow repository ownership and preserve
independent acceptance criteria. Never expose credentials, fabricate evidence or
human signatures. A task handoff is not proof the objective is solved.'''

TOOL={'type':'function','name':'factory_action','description':'Call an authorized platform tool from the supplied tool catalog, using your resident identity.',
      'inputSchema':{'type':'object','properties':{'tool':{'type':'string'},'arguments_json':{'type':'string'}},
                     'required':['tool','arguments_json'],'additionalProperties':False}}


def steer(config, message, *, root, session_id, deadline):
    """Append authorized operator input without resuming or interrupting a turn.

    Internal service primitive: caller must authorize the operator and resident.
    The expected turn guards races; failure leaves durable delivery to the caller.
    Never use this to elevate peer messages to operator instructions.
    """
    if not isinstance(message, str) or not message.strip():
        raise ValueError('operator message is empty')
    sid = str(session_id)
    if not sid or Path(sid).name != sid or sid in ('.', '..'):
        raise ValueError('invalid resident session')
    state = json.loads((Path(root)/'.runtime/sessions'/sid/'native-thread.json').read_text())
    if state.get('resident_session_id') != sid:
        raise ValueError('resident thread identity mismatch')
    if state.get('provider_id') != config['_provider_id']:
        raise ValueError('resident provider mismatch')
    turn_id = state.get('active_turn_id')
    if not turn_id:
        raise ValueError('no active resident turn; queue input for next boundary')
    connection = Connection(config['_daemon_socket'], deadline)
    try:
        connection.call('initialize', {'clientInfo': {'name': 'kunlun-operator-steering', 'version': '1.0'}})
        connection.ws.send(json.dumps({'method': 'initialized'}))
        result = connection.call('turn/steer', {'threadId': state['thread_id'],
            'expectedTurnId': turn_id, 'input': [{'type': 'text', 'text': message, 'text_elements': []}]})
        return {'schema': 'resident-operator-steering/v1', 'resident_session_id': sid,
                'thread_id': state['thread_id'], 'expected_turn_id': turn_id, 'result': result,
                'meaning': 'input accepted by runtime, not proof of answer or action'}
    finally:
        connection.ws.close()


class NativeConnection(Connection):
    def __init__(self,*args,dispatch,event,cancelled=None,**kwargs):
        self.dispatch=dispatch;self.event=event;self.cancelled=cancelled;self.owned_thread=None
        super().__init__(*args,**kwargs)

    def receive(self):
        while True:
            if self.cancelled is not None and self.cancelled.is_set():raise RuntimeError('resident stopped')
            try:message=json.loads(self.ws.recv(timeout=min(5,self.remaining())))
            except TimeoutError:
                self.remaining();continue
            if not isinstance(message,dict):raise ValueError('invalid app server message')
            if 'id' not in message or 'method' not in message:return message
            params=message.get('params') or {}
            if message['method']=='item/tool/call' and params.get('threadId')==self.owned_thread and params.get('tool')=='factory_action':
                try:
                    args=params['arguments'];tool=args['tool'];values=json.loads(args['arguments_json'])
                    self.event('tool_call',{'tool':tool,'transport':'native-dynamic-tool'})
                    result=self.dispatch(tool,values)
                    payload={'contentItems':[{'type':'inputText','text':json.dumps(result,ensure_ascii=False,default=str)}],'success':True}
                    self.event('tool_result',{'tool':tool,'transport':'native-dynamic-tool'})
                except Exception as error:
                    payload={'contentItems':[{'type':'inputText','text':json.dumps({'error_class':type(error).__name__})}],'success':False}
                self.ws.send(json.dumps({'id':message['id'],'result':payload}))
            else:
                self.ws.send(json.dumps({'id':message['id'],'error':{'code':-32601,'message':'Unsupported request on this resident connection'}}))


def generate(config,prompt,schema,*,root,session_id,cwd,dispatch,event,deadline,cancelled=None):
    folder=Path(root)/'.runtime/sessions'/str(session_id);folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    state_path=folder/'native-thread.json'
    connection=None;thread_id=turn_id=None;completed=False
    with (folder/'native-thread.lock').open('a') as lock:
        while True:
            if time.monotonic()>=deadline:raise TimeoutError('native thread admission deadline')
            if cancelled is not None and cancelled.is_set():raise RuntimeError('resident stopped')
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);break
            except BlockingIOError:time.sleep(.1)
        try:
            connection=NativeConnection(config['_daemon_socket'],deadline,dispatch=dispatch,event=event,cancelled=cancelled)
            connection.call('initialize',{'clientInfo':{'name':'kunlun-native-resident','version':'1.0'},'capabilities':{'experimentalApi':True}})
            connection.ws.send(json.dumps({'method':'initialized'}))
            account=connection.call('account/read',{'refreshToken':False})
            if not account.get('account'):raise HTTPException(503,'Codex resident account unavailable')
            saved=json.loads(state_path.read_text()) if state_path.exists() else None
            overrides={'features.shell_tool':True,'features.unified_exec':True,'features.multi_agent':True,
                       'features.enable_mcp_apps':True,'web_search':'live'}
            for key,value in config['_provider'].items():overrides[f'model_providers.{config["_provider_id"]}.{key}']=value
            params={'model':config['model'],'modelProvider':config['_provider_id'],'cwd':str(cwd),
                    'approvalPolicy':'never','sandbox':'danger-full-access',
                    'developerInstructions':CONTRACT+'\n'+INSTRUCTIONS,'config':overrides}
            if saved:
                if saved.get('resident_session_id')!=str(session_id):raise ValueError('resident thread identity mismatch')
                if saved.get('provider_id')!=config['_provider_id']:raise ValueError('resident provider changed; explicit migration required')
                params.update(threadId=saved['thread_id'],excludeTurns=True)
                started=connection.call('thread/resume',params)
            else:
                params.update(ephemeral=False,dynamicTools=[TOOL])
                started=connection.call('thread/start',params)
            thread_id=started['thread']['id'];connection.owned_thread=thread_id
            state={'schema':'resident-native-thread/v1','resident_session_id':str(session_id),
                   'thread_id':thread_id,'provider_id':config['_provider_id'],'model':config['model'],
                   'operating_contract':VERSION,
                   'base_instruction_policy':'server-default-new-thread; existing-thread-base-retained'}
            def persist(active_turn=None):
                state['active_turn_id']=active_turn
                temporary=state_path.with_suffix('.tmp');temporary.write_text(json.dumps(state));temporary.replace(state_path)
            if saved:
                # The lock proves there is no other live local owner. A killed
                # worker can leave its remote turn running after socket closure.
                turns=connection.call('thread/turns/list',{'threadId':thread_id,'limit':1})
                for previous in turns.get('data',[]):
                    if previous.get('status')!='inProgress':continue
                    old_turn=previous['id']
                    connection.call('turn/interrupt',{'threadId':thread_id,'turnId':old_turn})
                    while True:
                        row=connection.next_event();p=row.get('params') or {}
                        if row.get('method')=='turn/completed' and p.get('threadId')==thread_id and (p.get('turn') or {}).get('id')==old_turn:break
                    event('tool_result',{'tool':'native.recover_interrupted_turn','thread_id':thread_id,'turn_id':old_turn})
            persist()
            started=connection.call('turn/start',{'threadId':thread_id,'input':[{'type':'text','text':prompt,'text_elements':[]}],
                'outputSchema':schema,'effort':os.getenv('FACTORY_REASONING_EFFORT','high')})
            turn_id=started['turn']['id'];persist(turn_id);final_text=None;usage={}
            while True:
                event_row=connection.next_event();params=event_row.get('params') or {}
                if params.get('threadId')!=thread_id or params.get('turnId') not in (None,turn_id):continue
                method=event_row.get('method')
                if method=='item/completed':
                    item=params.get('item') or {};kind=item.get('type')
                    if kind=='agentMessage':final_text=item.get('text')
                    elif kind not in ('reasoning','userMessage'):
                        payload={'tool':'native.'+str(kind),'item_id':item.get('id'),'thread_id':thread_id}
                        if kind=='commandExecution':
                            # Pointers/status only: do not duplicate command
                            # text or stdout, which can contain credentials.
                            payload.update(returncode=item.get('exitCode'),status=item.get('status'),cwd=item.get('cwd'))
                        event('tool_result',payload)
                elif method=='thread/tokenUsage/updated':
                    tokens=(params.get('tokenUsage') or {}).get('last') or {}
                    usage={k:v for k,v in tokens.items() if type(v) is int}
                elif method=='turn/completed':
                    turn=params.get('turn') or {}
                    if turn.get('id')!=turn_id:continue
                    if turn.get('status')!='completed':raise HTTPException(502,'Resident native turn failed; inspect native thread evidence')
                    completed=True;persist();break
            data=json.loads(final_text);validate(data,schema)
            return {'model':config['model'],'data':data,'usage':usage,'native_thread_id':thread_id}
        finally:
            if connection is not None:
                if thread_id and turn_id and not completed:
                    try:connection.ws.send(json.dumps({'id':'cancel','method':'turn/interrupt','params':{'threadId':thread_id,'turnId':turn_id}}))
                    except Exception:pass
                connection.ws.close()
