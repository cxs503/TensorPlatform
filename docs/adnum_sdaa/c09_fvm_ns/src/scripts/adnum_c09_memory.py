"""Independent process RSS high-water probe of one residual JVP."""
import json
import resource
import subprocess
import sys
from pathlib import Path

import torch
from scripts.adnum_c09 import setup


def probe(n, mode):
    torch.set_num_threads(1)
    s=setup(4)
    for _ in range(3):
        s.residual_action(s.velocity,s.velocity,s.velocity,backend=mode)
    s=setup(n)
    u=s.velocity
    v=torch.randn(u.shape,dtype=u.dtype,generator=torch.Generator().manual_seed(9))
    before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    out=s.residual_action(u,u,v,backend=mode)
    after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(n=n,mode=mode,baseline_kib=before,peak_kib=after,
                delta_kib=after-before,output_bytes=out.numel()*out.element_size())


if __name__=='__main__':
    if len(sys.argv)==3:
        print(json.dumps(probe(int(sys.argv[1]),sys.argv[2])))
    else:
        rows=[]
        for n in (8,16,32):
            for mode in ('analytic','fd','ad'):
                r=json.loads(subprocess.check_output([sys.executable,'-m',
                    'scripts.adnum_c09_memory',str(n),mode],text=True))
                rows.append(r)
                print(r,flush=True)
                Path('c09_memory.json').write_text(json.dumps(rows,indent=2)+'\n')
