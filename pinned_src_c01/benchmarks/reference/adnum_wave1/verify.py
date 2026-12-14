"""Check numerical gates in the existing evidence; no timing gate is hidden."""
import json
from pathlib import Path

r=json.loads(Path('evidence.json').read_text())
s=json.loads(Path('fd_sensitivity.json').read_text())
assert len(r['rows'])==72 and all(len(x['samples'])==5 for x in r['rows'])
assert len(s)==24 and all(len(x['samples'])==5 for x in s)
for x in r['rows']:
    assert max(x['check'].values()) < 1e-6, x['check']
    if x['mode'] in {'analytic','energy_ad','fd_color','ad_color','analytic_jvp','ad_jvp'}:
        ref=next(y for y in r['rows'] if y['kind']==x['kind'] and y['alpha']==x['alpha'] and y['n']==x['n'] and y['mode']=='analytic')
        for a in x['samples']:
            assert a['converged'] and a['residual']<1e-8
            assert abs(a['relative_l2']-ref['samples'][0]['relative_l2'])<1e-8
for x in s:
    assert all(a['converged'] and a['residual']<1e-8 for a in x['samples'])
print('PASS: 72 configurations, 24 FD step configurations, derivative gates and successful-path solution-error equivalence; performance is separately reported.')
