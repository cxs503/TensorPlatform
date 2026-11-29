"""Operator-authorized host execution shared by every resident chat model.

This deliberately uses the service user's OS authority. It is not a hostile
tenant sandbox. The operator policy is never selectable by a model prompt.
"""
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid


CATALOG = {
    'execution.exec': '{command:str,cwd?:str,yield_seconds?:number}: run any bash command with network and service-user filesystem authority; long commands return session_id, persisted log and PID; no command allowlist',
    'execution.poll': '{session_id:str,offset?:int,limit?:int,terminate?:bool}: read a persisted command log/status, optionally terminate its process group; cursors are byte offsets',
    'execution.read': '{path:str,offset?:int,limit?:int}: read any service-user-readable UTF-8 file, with paging and SHA256; do not expose credentials or other agents private memory',
    'execution.write': '{path:str,content:str}: write any service-user-writable file; respect repository boundaries, frozen evaluators and concurrent changes',
}


def policy(root):
    path=Path(root)/'config/agent-runtime-policy.v1.json'
    if not path.exists():return {}
    data=json.loads(path.read_text())
    if data.get('schema')!='agent-runtime-policy/v1':raise ValueError('unknown agent execution policy')
    return data if data.get('enabled') is True else {}


def redact(text):
    for name,value in os.environ.items():
        if len(value)>=8 and re.search(r'(secret|password|api_key|access_token|authorization)',name,re.I):
            text=text.replace(value,'[REDACTED: credential]')
    return re.sub(r'\bsk-[A-Za-z0-9_-]{12,}', '[REDACTED: credential]',text)


class HostExecution:
    def __init__(self,root,session_id):
        self.root=Path(root);self.session_id=str(session_id)
        self.base=self.root/'.runtime/sessions'/self.session_id/'commands'

    def call(self,name,args):
        if not policy(self.root):raise ValueError('host execution is not operator-enabled')
        self.base.mkdir(parents=True,exist_ok=True,mode=0o700)
        if name=='execution.read':
            import hashlib
            p=Path(args['path']).expanduser()
            if not p.is_absolute():p=self.root/p
            offset=max(0,int(args.get('offset',0)));limit=max(1,min(200000,int(args.get('limit',24000))))
            with p.open('rb') as f:
                digest=hashlib.file_digest(f,'sha256').hexdigest();f.seek(offset);raw=f.read(limit)
            return {'path':str(p),'sha256':digest,'offset':offset,'next_offset':offset+len(raw),'bytes':p.stat().st_size,'content':redact(raw.decode(errors='replace'))}
        if name=='execution.write':
            p=Path(args['path']).expanduser()
            if not p.is_absolute():p=self.root/p
            p.parent.mkdir(parents=True,exist_ok=True);p.write_text(args['content'])
            return {'path':str(p),'bytes':p.stat().st_size}
        if name=='execution.exec':
            command=args['command']
            if not isinstance(command,str) or not command.strip():raise ValueError('command required')
            sid=uuid.uuid4().hex;folder=self.base/sid;folder.mkdir(mode=0o700)
            cwd=Path(args.get('cwd',self.root)).expanduser().resolve()
            state={'session_id':sid,'cwd':str(cwd),'created_at':time.time(),'command':command}
            (folder/'process.json').write_text(json.dumps(state))
            with (folder/'process.log').open('wb') as log:
                child=subprocess.Popen([sys.executable,str(Path(__file__).with_name('execution_process.py')),str(folder)],cwd=cwd,stdout=log,stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,start_new_session=True)
            (folder/'pid').write_text(str(child.pid))
            until=time.monotonic()+max(0,min(60,float(args.get('yield_seconds',1))))
            while child.poll() is None and time.monotonic()<until:time.sleep(.1)
            return self.call('execution.poll',{'session_id':sid})
        if name=='execution.poll':
            sid=args['session_id']
            if not re.fullmatch(r'[0-9a-f]{32}',sid):raise ValueError('invalid command session')
            folder=self.base/sid;state=json.loads((folder/'process.json').read_text())
            pid=state.get('pid',int((folder/'pid').read_text()));running=False
            try:
                fields=Path(f'/proc/{pid}/stat').read_text().split(') ',1)[1].split()
                running=fields[0]!='Z' and ('start_ticks' not in state or fields[19]==state['start_ticks'])
            except FileNotFoundError:pass
            if args.get('terminate') and running:
                os.killpg(pid,signal.SIGTERM)
            offset=max(0,int(args.get('offset',0)));limit=max(1,min(200000,int(args.get('limit',24000))))
            with (folder/'process.log').open('rb') as f:f.seek(offset);raw=f.read(limit)
            return {k:v for k,v in dict(session_id=sid,pid=pid,running=running,returncode=state.get('returncode'),
                log_path=str(folder/'process.log'),offset=offset,next_offset=offset+len(raw),
                output=redact(raw.decode(errors='replace'))).items()}
        raise ValueError('unknown host execution tool')
