import json
from pathlib import Path
import sys
import time
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/factory'))
from execution_authority import HostExecution
from platform_evidence import sanitize_evidence
from services import factory_native_agent


def enabled(root):
    (root/'config').mkdir(exist_ok=True)
    (root/'config/agent-runtime-policy.v1.json').write_text(json.dumps({
        'schema':'agent-runtime-policy/v1','enabled':True,'goal':'fixture authority','authorization':'test only'}))


def wait(host,first):
    until=time.monotonic()+10
    while first['running'] and time.monotonic()<until:
        time.sleep(.05);first=host.call('execution.poll',{'session_id':first['session_id']})
    return first


def test_host_execution_persists_long_command_exit_and_network_access(tmp_path):
    enabled(tmp_path);host=HostExecution(tmp_path,'resident-a')
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200);self.end_headers();self.wfile.write(b'network-works')
        def log_message(self,*args):pass
    server=HTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        command=f"{sys.executable} -c \"import urllib.request,time;time.sleep(.2);print(urllib.request.urlopen('http://127.0.0.1:{server.server_port}').read().decode());raise SystemExit(7)\""
        first=host.call('execution.exec',{'command':command,'yield_seconds':0})
        restored=HostExecution(tmp_path,'resident-a');done=wait(restored,first)
        assert not done['running'] and done['returncode']==7 and 'network-works' in done['output']
        with pytest.raises(FileNotFoundError):HostExecution(tmp_path,'resident-b').call('execution.poll',{'session_id':first['session_id']})
    finally:server.shutdown()


def test_authority_is_operator_controlled_and_hashes_are_not_credentials(tmp_path,monkeypatch):
    host=HostExecution(tmp_path,'resident-a')
    with pytest.raises(ValueError,match='operator-enabled'):host.call('execution.exec',{'command':'true'})
    enabled(tmp_path);digest='a'*64
    raw=json.dumps({'source_sha256':digest,'run_id':'1790000000-12','api_key':'private-value','input_tokens':123})
    result=json.loads(sanitize_evidence(raw))
    assert result['source_sha256']==digest and result['run_id']=='1790000000-12' and result['input_tokens']==123
    assert 'private-value' not in json.dumps(result)
    p=tmp_path/'outside-original-allowlist/new.txt'
    host.call('execution.write',{'path':str(p),'content':'actual file'})
    assert host.call('execution.read',{'path':str(p)})['content']=='actual file'


class WebSocket:
    def __init__(self):self.sent=[];self.queue=[];self.closed=False
    def send(self,raw):
        r=json.loads(raw);self.sent.append(r);method=r.get('method')
        if not method or method=='initialized':return
        value={'data':[{'id':'orphan','status':'inProgress'}]} if method=='thread/turns/list' else {'account':{'type':'existing'}} if method=='account/read' else {'thread':{'id':'resident-thread'}} if method.startswith('thread/') else {'turn':{'id':'turn','status':'inProgress'}} if method=='turn/start' else {}
        self.queue.append({'id':r['id'],'result':value})
        if method=='turn/interrupt':
            self.queue.append({'method':'turn/completed','params':{'threadId':'resident-thread','turn':{'id':r['params']['turnId'],'status':'interrupted'}}})
        if method=='turn/start':
            self.queue.extend([
                {'id':900,'method':'item/tool/call','params':{'threadId':'resident-thread','turnId':'turn','callId':'c1','tool':'factory_action','arguments':{'tool':'execution.read','arguments_json':'{"path":"fixture.txt"}'}}},
                {'method':'item/completed','params':{'threadId':'resident-thread','turnId':'turn','item':{'type':'commandExecution','id':'shell1'}}},
                {'method':'item/completed','params':{'threadId':'resident-thread','turnId':'turn','item':{'type':'agentMessage','text':'{"marker":"done"}'}}},
                {'method':'turn/completed','params':{'threadId':'resident-thread','turn':{'id':'turn','status':'completed'}}}])
    def recv(self,timeout):
        if not self.queue:raise TimeoutError
        return json.dumps(self.queue.pop(0))
    def close(self):self.closed=True


def test_native_thread_has_tools_and_is_resumed_only_for_same_resident(tmp_path,monkeypatch):
    sockets=[]
    def connect(*args,**kwargs):
        ws=WebSocket();sockets.append(ws);return ws
    monkeypatch.setattr('services.factory_codex_daemon.unix_connect',connect)
    config={'model':'gpt-6.1-sol','_daemon_socket':'fixture','_provider_id':'local','_provider':{}}
    calls=[];events=[]
    for _ in range(2):
        result=factory_native_agent.generate(config,'do real work',{'type':'object','properties':{'marker':{'type':'string'}},'required':['marker']},root=tmp_path,session_id='resident-a',cwd=tmp_path,
            dispatch=lambda tool,args:calls.append((tool,args)) or {'content':'actual observation'},event=lambda *args:events.append(args),deadline=time.monotonic()+10)
        assert result['data']=={'marker':'done'}
    first=next(r for r in sockets[0].sent if r.get('method')=='thread/start')['params']
    assert first['sandbox']=='danger-full-access' and first['ephemeral'] is False
    assert 'baseInstructions' not in first
    assert 'overall objective' in first['developerInstructions']
    resumed=next(r for r in sockets[1].sent if r.get('method')=='thread/resume')['params']
    assert 'overall objective' in resumed['developerInstructions']
    assert 'baseInstructions' not in resumed
    assert first['config']['features.shell_tool'] and first['config']['features.unified_exec']
    assert any(r.get('method')=='thread/resume' for r in sockets[1].sent)
    assert any(r.get('method')=='turn/interrupt' and r['params']['turnId']=='orphan' for r in sockets[1].sent)
    assert len(calls)==2 and any(e[1]['tool']=='native.commandExecution' for e in events)
    assert all(any(r.get('id')==900 and r.get('result',{}).get('success') for r in ws.sent) for ws in sockets)
    p=tmp_path/'.runtime/sessions/resident-a/native-thread.json';state=json.loads(p.read_text());state['resident_session_id']='resident-b';p.write_text(json.dumps(state))
    with pytest.raises(ValueError,match='identity mismatch'):
        factory_native_agent.generate(config,'do work',{},root=tmp_path,session_id='resident-a',cwd=tmp_path,dispatch=lambda *args:None,event=lambda *args:None,deadline=time.monotonic()+10)
