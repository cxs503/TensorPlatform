#!/usr/bin/env python3
"""Generate report figures from machine-generated SDAA results (zero hand-copy)."""
import json, os, glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, 'figures')
os.makedirs(FIG, exist_ok=True)


def load(phase):
    p = os.path.join(HERE, 'sdaa_out', phase, 'results.json')
    return json.load(open(p))['phases'][phase]


def fig_local():
    d = load('local')
    L = [r for r in d['links'] if r['dtype'] == 'fp64']
    Ns = [r['nlinks'] for r in L]
    arms = ['A0', 'A1-orig', 'A1-opt', 'A2', 'A3', 'A4', 'A5']
    fig, ax = plt.subplots(figsize=(8, 5))
    styles = {'A0': 'o-', 'A1-orig': 's--', 'A1-opt': 's:', 'A2': '^-.',
              'A3': 'D-', 'A4': 'v-', 'A5': 'P-.'}
    for arm in arms:
        ys = []
        for r in L:
            v = r['arms'].get(arm)
            ys.append(v['stat']['median'] if isinstance(v, dict) and 'stat' in v else np.nan)
        ax.plot(Ns, ys, styles[arm], label=arm, markersize=5)
    ax.set_xscale('log'); ax.set_yscale('log')
    ax.set_xlabel('cut links N (log)'); ax.set_ylabel('median time ms (log)')
    ax.set_title('C13 local BFL operator: per-arm median time vs batch cut-links (FP64, SDAA)')
    ax.grid(True, which='both', alpha=.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'local_scaling.png'), dpi=78)
    plt.close(fig)


def fig_traj_overhead():
    d = load('traj')
    T = [r for r in d['traj'] if r['dtype'] == 'fp64']
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for ax, arm, title in ((axes[0], 'A3', 'A3 native reverse AD (no ckpt)'),
                           (axes[1], 'A5', 'A5 optimized (precomputed idx + ckpt4)')):
        Nts = sorted(set(r['Nt'] for r in T))
        for n in (32, 64, 128):
            xs, ys = [], []
            for r in T:
                if r['n'] != n:
                    continue
                v = r['arms'].get(arm)
                if isinstance(v, dict) and 'overhead' in v:
                    xs.append(r['Nt']); ys.append(v['overhead'])
            ax.plot(xs, ys, '-o', label='n=%d' % n, markersize=4)
        ax.axhline(3.0, color='red', ls=':', lw=1, label='3x target')
        ax.set_xlabel('Nt (time steps)'); ax.set_ylabel('(Tf+Tb)/T0')
        ax.set_title(title); ax.grid(alpha=.3); ax.legend(fontsize=8)
    fig.suptitle('C13 trajectory: forward+backward overhead ratio vs Nt (FP64, SDAA)')
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'traj_overhead.png'), dpi=78)
    plt.close(fig)


def fig_traj_memory():
    d = load('traj')
    T = [r for r in d['traj'] if r['dtype'] == 'fp64' and r['n'] == 128]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for arm, mk in (('A3', 'o'), ('A4', 's'), ('A5', 'D')):
        xs, ys = [], []
        for r in T:
            v = r['arms'].get(arm)
            if isinstance(v, dict) and v.get('peak_mem_mb') is not None:
                xs.append(r['Nt']); ys.append(v['peak_mem_mb'])
        ax.plot(xs, ys, '-%s' % mk, label=arm)
    ax.set_xlabel('Nt (time steps)'); ax.set_ylabel('peak memory MB')
    ax.set_title('C13 trajectory peak memory vs Nt (n=128, FP64, SDAA)')
    ax.grid(alpha=.3); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'traj_memory.png'), dpi=78)
    plt.close(fig)


def fig_opt():
    d = load('opt')
    O = d['opt']
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    for ax, name, title in ((axes[0], 'peak_mem_mb', 'peak memory'),
                            (axes[1], 'tb_ms', 'backward time')):
        for r in O:
            dt = r['dtype']
            b = r.get('before', {}).get(name)
            a = r.get('after', {}).get(name)
            if b is None or a is None:
                continue
            x = np.arange(2)
            ax.bar(x + (0 if dt == 'fp64' else .4), [b, a], width=.38,
                   label='%s' % dt, alpha=.9)
        ax.set_xticks([.2, .6]); ax.set_xticklabels(['before (BFL, no ckpt)', 'after (BFOpt, ckpt4)'])
        ax.set_title(title); ax.grid(alpha=.3, axis='y'); ax.legend(fontsize=8)
    fig.suptitle('C13 A5 optimization before/after (n=64, Nt=40, SDAA)')
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'opt_before_after.png'), dpi=78)
    plt.close(fig)


if __name__ == '__main__':
    fig_local()
    fig_traj_overhead()
    fig_traj_memory()
    fig_opt()
    print('figures:', sorted(os.listdir(FIG)))
