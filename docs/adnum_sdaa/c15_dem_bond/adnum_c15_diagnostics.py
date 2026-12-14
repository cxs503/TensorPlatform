"""Independent event-flow finite differences and process RSS diagnostics."""
import json
import resource
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch
from examples.adnum_c15 import case, independent


def independent_jacobians():
    model, p = case(6)
    rows = []
    for q in p:
        q = q.numpy()
        value, active = independent(q, model)
        h = q*1e-5
        columns = []
        for i in range(3):
            d = np.zeros_like(q)
            d[i] = h[i]
            plus, ap = independent(q+d, model)
            minus, am = independent(q-d, model)
            assert ap == am == active
            columns.append((plus-minus)/(2*h[i]))
        fd = np.stack(columns, axis=1)
        got = model.jacobian(torch.from_numpy(q)[None], backend='ad')[0].numpy()
        error = np.linalg.norm(got-fd)/max(np.linalg.norm(fd), 1e-30)
        assert error < 1e-7
        rows.append(dict(parameters=q.tolist(), event=active, value=value.tolist(),
                         independent_fd=fd.tolist(), ad=got.tolist(), relative_error=float(error)))
    return rows


def probe(n, mode):
    torch.set_num_threads(1)
    m, p = case(32)
    for _ in range(3):
        m.jacobian(p, backend=mode)
    m, p = case(n)
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    j = m.jacobian(p, backend=mode)
    after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(pairs=n, mode=mode, baseline_kib=before, peak_kib=after,
                delta_kib=after-before, output_bytes=j.numel()*j.element_size())


if __name__ == '__main__':
    if len(sys.argv) == 3:
        print(json.dumps(probe(int(sys.argv[1]), sys.argv[2])))
    else:
        torch.set_num_threads(1)
        data = dict(independent_jacobians=independent_jacobians(), memory=[])
        for n in (4096, 32768):
            for mode in ('analytic', 'fd', 'ad'):
                row = json.loads(subprocess.check_output(
                    [sys.executable, '-m', 'examples.adnum_c15_diagnostics', str(n), mode],
                    text=True))
                data['memory'].append(row)
                print(row, flush=True)
        Path('c15_diagnostics.json').write_text(json.dumps(data, indent=2)+'\n')
        print('Independent FD max relative error:',
              max(r['relative_error'] for r in data['independent_jacobians']))
