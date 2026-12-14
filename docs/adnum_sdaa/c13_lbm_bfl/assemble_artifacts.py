#!/usr/bin/env python3
"""Assemble final machine-generated artifacts from sdaa_out/ (zero hand-copy)."""
import json, os, hashlib, datetime, glob

HERE = os.path.dirname(os.path.abspath(__file__))


def load(phase):
    return json.load(open(os.path.join(HERE, 'sdaa_out', phase, 'results.json')))['phases'][phase]


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    local = load('local')
    traj = load('traj')
    opt = load('opt')
    info = json.load(open(os.path.join(HERE, 'sdaa_out', 'info', 'results.json')))['phases']['info']

    # ---- optimization_before_after.json ----
    oba = {
        'schema': 'adnum-c13-sdaa/opt-before-after/1',
        'generated_utc': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
        'description': ('A5 optimization: before = BFL (per-call index arithmetic, no '
                        'checkpoint); after = BFOptimized (precomputed flat index + wall '
                        'coefficients, checkpoint k=4). Same math, same objective, same '
                        'direction. dJ_dir must match (mathematical equivalence).'),
        'configs': []
    }
    for r in opt['opt']:
        b, a = r.get('before', {}), r.get('after', {})
        row = {'n': r['n'], 'Nt': r['Nt'], 'dtype': r['dtype']}
        for name in ('before', 'after'):
            v = r.get(name, {})
            row[name] = {
                'fwd_median_ms': v.get('stat', {}).get('median'),
                'fwd_samples_ms': v.get('stat', {}).get('raw'),
                'backward_ms': v.get('tb_ms'),
                'peak_mem_mb': v.get('peak_mem_mb'),
                'dJ_dir': v.get('dJ_dir'),
            }
        if b.get('dJ_dir') is not None and a.get('dJ_dir') is not None:
            row['math_equivalence_abs_diff'] = abs(b['dJ_dir'] - a['dJ_dir'])
            row['math_equivalence_rel_diff'] = abs(b['dJ_dir'] - a['dJ_dir']) / abs(b['dJ_dir'])
        if b.get('peak_mem_mb') and a.get('peak_mem_mb'):
            row['peak_mem_reduction_frac'] = 1 - a['peak_mem_mb'] / b['peak_mem_mb']
        if b.get('tb_ms') and a.get('tb_ms'):
            row['backward_time_change_frac'] = a['tb_ms'] / b['tb_ms'] - 1
        oba['configs'].append(row)
    json.dump(oba, open(os.path.join(HERE, 'optimization_before_after.json'), 'w'), indent=1)

    # ---- consolidated results.json ----
    consolidated = {
        'schema': 'adnum-c13-sdaa/consolidated/1',
        'generated_utc': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
        'fixed_target': 'TensorLBM PR #3439 @ 1649ae2ec096c547655f27677a06ffc3314c5b58',
        'device': info,
        'local_operator': local,
        'trajectory': traj,
        'optimization': opt,
    }
    json.dump(consolidated, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)

    # ---- consolidated timings.csv (merge all phase csvs) ----
    rows = ['phase,part,config,arm,dtype,metric,unit,value']
    for phase in ('local', 'traj', 'opt'):
        p = os.path.join(HERE, 'sdaa_out', phase, 'timings.csv')
        if os.path.exists(p):
            for line in open(p).read().strip().splitlines()[1:]:
                rows.append(line)
    open(os.path.join(HERE, 'timings.csv'), 'w').write('\n'.join(rows) + '\n')

    # ---- SHA256SUMS.txt ----
    files = []
    for pat in ('*.json', '*.csv', '*.txt', '*.md', '*.log', '*.py', '*.sh'):
        files += glob.glob(os.path.join(HERE, pat))
    files += glob.glob(os.path.join(HERE, 'figures', '*.png'))
    for phase in ('local', 'traj', 'opt', 'info', 'probe'):
        for fn in ('results.json', 'timings.csv', 'driver.log', 'docker.log'):
            p2 = os.path.join(HERE, 'sdaa_out', phase, fn)
            if os.path.exists(p2):
                files.append(p2)
    files = sorted(set(f for f in files if os.path.basename(f) != 'SHA256SUMS.txt'))
    lines = []
    for f in files:
        lines.append('%s  %s' % (sha256(f), os.path.relpath(f, HERE)))
    open(os.path.join(HERE, 'SHA256SUMS.txt'), 'w').write('\n'.join(lines) + '\n')
    print('artifacts written; %d files hashed' % len(lines))


if __name__ == '__main__':
    main()
