"""Cold process high-water RSS; separate subprocess per method. Linux KiB."""
import sys, json, time, resource, subprocess
from pathlib import Path

def probe(n, mode):
    import numpy as np
    import torch
    from torch.func import jvp
    from benchmark import problem
    R,J,C,_,u=problem(n,10.,'diffusion');v=torch.cos(torch.arange(n,dtype=torch.float64)); baseline=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    t=time.perf_counter()
    if mode=='analytic': A=J(u); out=A@v.numpy()
    elif mode=='fd_color': A=C(u,'fd');out=A@v.numpy()
    elif mode=='ad_color': A=C(u,'ad');out=A@v.numpy()
    else: A=None;out=jvp(R,(u,),(v,))[1].numpy()
    elapsed=time.perf_counter()-t; peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(n=n,mode=mode,baseline_rss_kib=baseline,peak_rss_kib=peak,delta_rss_kib=peak-baseline,cold_seconds=elapsed,explicit_jacobian_bytes=0 if A is None else A.data.nbytes+A.indices.nbytes+A.indptr.nbytes,output_norm=float(np.linalg.norm(out)))
if __name__=='__main__':
    if len(sys.argv)==3:print(json.dumps(probe(int(sys.argv[1]),sys.argv[2])))
    else:
        rows=[]
        for n in (4095,32767):
            for mode in ('analytic','fd_color','ad_color','ad_jvp'):
                r=json.loads(subprocess.check_output([sys.executable,__file__,str(n),mode],text=True));rows.append(r);print(r,flush=True)
        Path('memory.json').write_text(json.dumps(rows,indent=2)+'\n')
