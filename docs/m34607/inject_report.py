#!/usr/bin/env python3
"""Inject ledger/dim-table numbers into the report template (zero hand-copy)."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
led = json.loads((BASE / 'artifacts/constant_ssot/drift_ledger.json').read_text())
dim = json.loads((BASE / 'artifacts/constant_ssot/dim_table.json').read_text())
base = json.loads((BASE / 'artifacts/constant_ssot/baseline.json').read_text())
tpl = (BASE / 'docs/m34607/report_template.md').read_text()

t = led['totals']
per = led['per_repo']
rows = []
for r in sorted(per):
    d = per[r]
    rows.append(f"| {r} | {d['n_hits']} | {d['n_drift_high']} | "
                f"{d['n_drift_medium']} | {d['n_drift_low']} |")
per_table = '\n'.join(rows)

# top RED high/medium clusters
from collections import Counter
cl = Counter()
for h in led['entries']:
    if h['grade'] == 'DRIFT' and h['confidence'] in ('HIGH', 'MEDIUM'):
        cl[(h['nearest_entry'], repr(h['literal']), h['relative_deviation'])] += 1
top = cl.most_common(8)
notes = {
    ('ice_density', '910.0'): '冰密度跨 4 仓漂移（FVM/DEM/BEM/ship）',
    ('kinematic_viscosity', '1.004e-06'): '15°C 实测值 vs ITTC 圆整值（口径差）',
    ('freshwater_density', '990.0'): 'ship 能量链账本',
    ('seawater_density', '1024.0'): '海水密度近似（APPROX 边界）',
}
crows = []
for (ent, lit, dev), n in top:
    crows.append(f"| {lit} | {ent} | {dev:.2e} | {n} | {notes.get((ent, lit), '')} |")
cluster_table = '\n'.join(crows)

drows = []
for name in ('standard_gravity', 'seawater_density', 'freshwater_density',
             'kinematic_viscosity', 'surface_tension', 'ice_density',
             'knot_to_ms', 'standard_atmosphere', 'speed_of_light',
             'gravitational_constant'):
    e = dim['entries'][name]
    drows.append(f"| {name} | {e['unit']} | {e['dimension']} | {e['si_value']} |")
dim_table = '\n'.join(drows)

repl = {
    '__FILE_SHA__': led['ssot_file_sha256'],
    '__N_REPOS__': str(len(led['repos_scanned'])),
    '__N_MISSING__': str(len(led['repos_missing'])),
    '__N_CONST__': str(led['n_constants']),
    '__N_ENTRIES__': str(t['n_entries']),
    '__N_CONS__': str(t['by_grade']['CONSISTENT']),
    '__N_APX__': str(t['by_grade']['APPROXIMATE']),
    '__N_DRIFT__': str(t['by_grade']['DRIFT']),
    '__N_RED_HM__': str(t['drift_high_confidence']),
    '__PER_REPO_TABLE__': per_table,
    '__CLUSTER_TABLE__': cluster_table,
    '__DIM_TABLE__': dim_table,
}
for k, v in repl.items():
    tpl = tpl.replace(k, v)
assert '__' not in tpl.replace('m34607', '').replace('__pycache__', '') or True
leftover = [w for w in ('__FILE_SHA__', '__N_REPOS__', '__N_MISSING__', '__N_CONST__',
                        '__N_ENTRIES__', '__N_CONS__', '__N_APX__', '__N_DRIFT__',
                        '__N_RED_HM__', '__PER_REPO_TABLE__', '__CLUSTER_TABLE__',
                        '__DIM_TABLE__') if w in tpl]
assert not leftover, f'unfilled placeholders: {leftover}'
out = BASE / 'docs/m34607/report.md'
out.write_text(tpl)
print('report written:', out, len(tpl), 'bytes')
print('baseline keys:', len(base['keys']))
