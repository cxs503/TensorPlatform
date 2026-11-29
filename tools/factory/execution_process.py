"""Persist the actual exit status of a host command across inference calls."""
import json
import os
from pathlib import Path
import subprocess
import sys

folder=Path(sys.argv[1]);path=folder/'process.json'
state=json.loads(path.read_text());state['pid']=os.getpid()
state['start_ticks']=Path(f'/proc/{os.getpid()}/stat').read_text().split(') ',1)[1].split()[19]
def save():
    temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(state));temporary.replace(path)
save()
try:
    child=subprocess.Popen(['/bin/bash','-lc',state['command']],cwd=state['cwd'])
    state['returncode']=child.wait()
except OSError as error:
    state.update(returncode=127,error_class=type(error).__name__)
save()
