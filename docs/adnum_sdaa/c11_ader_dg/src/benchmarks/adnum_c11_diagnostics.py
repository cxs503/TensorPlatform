"""Independent characteristic finite differences and isolated RSS probes."""
import json
import resource
import subprocess
import sys
from pathlib import Path
import torch
from benchmarks.adnum_c11 import local_exact
from tensordg.ader_burgers import time_jet


def probe(n,mode):
    torch.set_num_threads(1)
    q=torch.randn(32,4,dtype=torch.float64,generator=torch.Generator().manual_seed(42))
    for _ in range(3): time_jet(q,mode)
    q=torch.randn(n,4,dtype=torch.float64,generator=torch.Generator().manual_seed(42))
    before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    out=time_jet(q,mode)
    after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(points=n,backend=mode,baseline_kib=before,peak_kib=after,delta_kib=after-before,
                output_bytes=out.numel()*out.element_size())


def fd_sweep():
    z=torch.tensor([[.8,.7,-.5,.4],[.5,-.2,.6,.8]],dtype=torch.float64)
    ref=time_jet(z)
    out=[]
    for h in (1e-2,1e-3,1e-4,1e-5,1e-6):
        a,b,c,d=[local_exact(z,t*h) for t in (-2,-1,1,2)]
        f0=z[:,0]
        est=torch.stack(((a-8*b+8*c-d)/(12*h),
                         (-a+16*b-30*f0+16*c-d)/(12*h*h),
                         (d-2*c+2*b-a)/(2*h**3)),-1)
        errors=[float((est[:,i]-ref[:,i+1]).norm()/ref[:,i+1].norm()) for i in range(3)]
        out.append(dict(h=h,relative_errors=errors))
    assert min(r['relative_errors'][2] for r in out)<1e-4
    return out


if __name__=='__main__':
    if len(sys.argv)==3:
        print(json.dumps(probe(int(sys.argv[1]),sys.argv[2])))
    else:
        data=dict(fd_sweep=fd_sweep(),memory=[])
        for n in (4096,32768):
            for mode in ('analytic','ad'):
                r=json.loads(subprocess.check_output([sys.executable,'-m',
                    'benchmarks.adnum_c11_diagnostics',str(n),mode],text=True))
                data['memory'].append(r)
                Path('c11_diagnostics.json').write_text(json.dumps(data,indent=2)+'\n')
        print(json.dumps(data,indent=2))
