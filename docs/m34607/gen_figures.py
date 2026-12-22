#!/usr/bin/env python3
"""Generate m34607 report figures from the drift ledger (zero hand-copy)."""
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parents[2]
LEDGER = json.loads((BASE / 'artifacts/constant_ssot/drift_ledger.json').read_text())
OUT = BASE / 'docs' / 'm34607'
OUT.mkdir(parents=True, exist_ok=True)

repos = sorted(LEDGER['per_repo'].keys())
# per-repo grade counts recomputed from entries (authoritative)
by_repo_grade = {r: Counter() for r in repos}
for h in LEDGER['entries']:
    by_repo_grade[h['repo']][h['grade']] += 1
cons = [by_repo_grade[r]['CONSISTENT'] for r in repos]
apx = [by_repo_grade[r]['APPROXIMATE'] for r in repos]
drift = [by_repo_grade[r]['DRIFT'] for r in repos]

# ---- Fig 1: per-repo grade distribution -------------------------------------
fig, ax = plt.subplots(figsize=(11, 5.5))
x = range(len(repos))
ax.bar(x, cons, label='CONSISTENT (rel<=1e-12)', color='#2a9d8f')
ax.bar(x, apx, bottom=cons, label='APPROXIMATE (1e-12,1e-3)', color='#e9c46a')
b3 = [c + a for c, a in zip(cons, apx)]
ax.bar(x, drift, bottom=b3, label='DRIFT (>=1e-3, RED)', color='#e76f51')
for i, r in enumerate(repos):
    hi = LEDGER['per_repo'][r]['n_drift_high'] + LEDGER['per_repo'][r]['n_drift_medium']
    ax.text(i, b3[i] + drift[i] + 150, f'RED(H+M)={hi}', ha='center', fontsize=7)
ax.set_xticks(list(x))
ax.set_xticklabels(repos, rotation=35, ha='right', fontsize=8)
ax.set_yscale('log')
ax.set_ylabel('literal hits in <1% window (log scale)')
ax.set_title('Cross-12-repo physical-constant drift ledger (m34607, SSOT sha256 '
             + LEDGER['ssot_file_sha256'][:12] + '...)')
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT / 'fig1_per_repo_drift.png', dpi=140)
plt.close(fig)

# ---- Fig 2: high-confidence drift clusters ----------------------------------
clusters = Counter()
for h in LEDGER['entries']:
    if h['grade'] == 'DRIFT' and h['confidence'] in ('HIGH', 'MEDIUM'):
        clusters[(h['nearest_entry'], repr(h['literal']))] += 1
top = clusters.most_common(12)
labels = [f"{lit} vs {ent}" for ent, lit in [t[0] for t in top]]
counts = [t[1] for t in top]
fig, ax = plt.subplots(figsize=(10, 5.5))
ax.barh(range(len(top)), counts, color='#e76f51')
ax.set_yticks(range(len(top)))
ax.set_yticklabels(labels, fontsize=9)
ax.invert_yaxis()
ax.set_xlabel('HIGH/MEDIUM-confidence DRIFT sites (RED)')
ax.set_title('Top cross-repo constant-drift clusters (RED, rel>=1e-3)')
for i, c in enumerate(counts):
    ax.text(c + 0.5, i, str(c), va='center', fontsize=8)
fig.tight_layout()
fig.savefig(OUT / 'fig2_drift_clusters.png', dpi=140)
plt.close(fig)

# ---- Fig 3: deviation spectrum with grading bands ----------------------------
import math
devs = [h['relative_deviation'] for h in LEDGER['entries']]
fig, ax = plt.subplots(figsize=(10, 5))
bins = [1e-13, 1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2]
n, _, _ = ax.hist([d for d in devs if d > 0], bins=bins, color='#264653',
                  edgecolor='white', log=True)
ax.axvspan(1e-13, 1e-12, color='#2a9d8f', alpha=0.25)
ax.axvspan(1e-12, 1e-3, color='#e9c46a', alpha=0.3)
ax.axvspan(1e-3, 1e-2, color='#e76f51', alpha=0.3)
ax.text(3e-13, n.max() * 0.8, 'CONSISTENT\n<=1e-12', fontsize=8, color='#1d5c54')
ax.text(3e-12, n.max() * 0.8, 'APPROXIMATE\n(1e-12,1e-3)', fontsize=8, color='#8a6d1a')
ax.text(3e-3, n.max() * 0.8, 'DRIFT (RED)\n>=1e-3', fontsize=8, color='#9c3d24')
ax.set_xscale('log')
ax.set_xlim(1e-13, 1e-2)
ax.set_xlabel('relative deviation vs nearest SSOT entry (log)')
ax.set_ylabel('count (log)')
ax.set_title(f'Deviation spectrum, {len(devs)} hits in the <1% detection window '
             f'(12 repos)')
fig.tight_layout()
fig.savefig(OUT / 'fig3_deviation_spectrum.png', dpi=140)
plt.close(fig)

# ---- summary numbers for the report ------------------------------------------
t = LEDGER['totals']
summary = {
    'ssot_file_sha256': LEDGER['ssot_file_sha256'],
    'n_constants': LEDGER['n_constants'],
    'repos_scanned': LEDGER['repos_scanned'],
    'repos_missing': LEDGER['repos_missing'],
    'totals': t,
    'per_repo': {r: LEDGER['per_repo'][r] for r in repos},
    'top_clusters': [{'entry': e, 'literal': l, 'n': n} for (e, l), n in top],
}
(OUT / 'figures_summary.json').write_text(json.dumps(summary, indent=2))
print(json.dumps(t, indent=2))
print('figures written to', OUT)
