"""Generate the m34564 report figures (state machine, C1 distances, C5 witness).

All numbers are read from the on-disk formal-verification artifacts
(``tools/m34564/lsm/{table,verdict}.json``) — zero hand-copying.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
LSM = REPO_ROOT / "tools" / "m34564" / "lsm"
OUT = REPO_ROOT / "docs" / "m34564" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

TERMINAL_COLOR = "#d62728"
WORKABLE_COLOR = "#2ca02c"
OTHER_COLOR = "#1f77b4"
INITIAL_COLOR = "#9467bd"


def load():
    table = json.loads((LSM / "table.json").read_text(encoding="utf-8"))
    verdict = json.loads((LSM / "verdict.json").read_text(encoding="utf-8"))
    return table, verdict


def fig_state_machine(table):
    G = nx.DiGraph()
    for s in table["states"]:
        G.add_node(s)
    for e in table["edges"]:
        G.add_edge(e["from"], e["to"])
    terminal = set(table["terminal"])
    workable = set(table["workable"])
    initial = table["initial"]

    def color(s):
        if s == initial:
            return INITIAL_COLOR
        if s in terminal:
            return TERMINAL_COLOR
        if s in workable:
            return WORKABLE_COLOR
        return OTHER_COLOR

    pos = nx.spring_layout(G, seed=7, k=1.6)
    fig, ax = plt.subplots(figsize=(8.5, 6))
    for u, v in G.edges():
        nx.draw_networkx_edges(G, pos, ax=ax, edgelist=[(u, v)], alpha=0.4,
                               arrows=True, arrowsize=14,
                               connectionstyle="arc3,rad=0.12",
                               min_source_margin=18, min_target_margin=18)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_color=[color(s) for s in G],
                           node_size=2600)
    nx.draw_networkx_labels(G, pos, ax=ax, font_size=8, font_weight="bold")
    ax.set_title("Mission-lifecycle state machine (12 states, "
                 f"{table['edge_count']} contract edges)\n"
                 "purple=initial(queued)  green=workable  red=terminal  blue=other",
                 fontsize=11)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(OUT / "fig1_state_machine.png", dpi=68)
    plt.close(fig)


def fig_c1_distances(verdict):
    c1 = verdict["c1_deadlock_free"]
    per = c1["per_state_min_terminal_distance"]
    items = sorted(per.items(), key=lambda kv: (kv[1] is None, kv[1]))
    labels = [k for k, _ in items]
    vals = [v if v is not None else 0 for _, v in items]
    colors = [TERMINAL_COLOR if v == 0 else "#ff9f43" for v in vals]
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    bars = ax.bar(labels, vals, color=colors)
    ax.axhline(c1["bound_steps"], color="k", ls="--", lw=1,
               label=f"C1 bound = {c1['bound_steps']} steps")
    ax.set_ylabel("shortest steps to a terminal state")
    ax.set_title("C1 deadlock-freedom: min distance to terminal per reachable "
                 f"state (max = {c1['max_min_terminal_distance']})")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=40, ha="right", fontsize=8)
    ax.legend()
    ax.set_ylim(0, max(c1["bound_steps"], max(vals)) + 1)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.05, str(v),
                ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "fig2_c1_terminal_distance.png", dpi=82)
    plt.close(fig)


def fig_c5_counterexample(verdict, table):
    c5 = verdict["c5_counterexample_generation"]
    ce = c5["illegal_edge_injection"]
    path = ce["path"]
    illegal_step = ce["illegal_step"]
    G = nx.DiGraph()
    for e in table["edges"]:
        G.add_edge(e["from"], e["to"])
    # keep only the states on the witness path
    sub = G.subgraph(path)
    pos = {s: (i, 0) for i, s in enumerate(path)}
    fig, ax = plt.subplots(figsize=(9, 2.6))
    legal = [(path[i], path[i + 1]) for i in range(illegal_step)]
    illegal = [(path[illegal_step], path[illegal_step + 1])]
    nx.draw_networkx_edges(sub, pos, ax=ax, edgelist=legal, edge_color=WORKABLE_COLOR,
                           arrows=True, arrowsize=18, width=2.2)
    nx.draw_networkx_edges(sub, pos, ax=ax, edgelist=illegal, edge_color=TERMINAL_COLOR,
                           arrows=True, arrowsize=20, width=3.0,
                           connectionstyle="arc3,rad=0.25")
    def _col(s):
        if s == table["initial"]:
            return INITIAL_COLOR
        return TERMINAL_COLOR if s in table["terminal"] else OTHER_COLOR
    nx.draw_networkx_nodes(sub, pos, ax=ax,
                           node_color=[_col(s) for s in sub.nodes()],
                           node_size=2200)
    nx.draw_networkx_labels(sub, pos, ax=ax, font_size=9, font_weight="bold")
    ax.set_title(f"C5 minimal counterexample for injected illegal edge "
                 f"{ce['edge']}\n"
                 f"green = valid contract prefix ({illegal_step} steps), "
                 f"red = injected illegal edge", fontsize=10)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(OUT / "fig3_c5_counterexample.png", dpi=82)
    plt.close(fig)


def main():
    table, verdict = load()
    fig_state_machine(table)
    fig_c1_distances(verdict)
    fig_c5_counterexample(verdict, table)
    print("figures written to", OUT)
    for f in sorted(OUT.glob("*.png")):
        print(" ", f.name, f.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
