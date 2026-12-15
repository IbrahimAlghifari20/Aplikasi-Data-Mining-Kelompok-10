"""Tata letak berlapis (atas -> bawah) untuk peta proses, tanpa Graphviz."""
from __future__ import annotations

from collections import defaultdict
from typing import Sequence

from .dfg import END, START


def layered_layout(nodes: Sequence[str], edges: Sequence[tuple], sweeps: int = 6):
    """nodes: nama simpul (termasuk START/END bila ada). edges: (src, dst, bobot).

    Mengembalikan (layers, back_edges): layers = list lapisan berisi nama simpul berurutan,
    back_edges = set (src, dst) yang menuju ke lapisan lebih atas / sama (loop).
    """
    nodes = list(dict.fromkeys(nodes))
    out_w: dict = defaultdict(dict)
    for s, d, w in edges:
        if s != d and s in nodes and d in nodes:
            out_w[s][d] = out_w[s].get(d, 0) + w

    # 1) buang siklus: DFS, jalur terberat dijelajahi dulu sehingga alur utama menjadi tulang punggung DAG
    state: dict = {}
    back: set = set()
    roots = ([START] if START in nodes else []) + [n for n in nodes if n != START]

    def dfs(u):
        state[u] = 1
        for v in sorted(out_w[u], key=lambda x: (-out_w[u][x], x)):
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2

    for r in roots:
        if r not in state:
            dfs(r)

    dag = {(s, d) for s in out_w for d in out_w[s] if (s, d) not in back}
    preds: dict = defaultdict(list)
    succs: dict = defaultdict(list)
    for s, d in dag:
        preds[d].append(s)
        succs[s].append(d)

    # 2) lapisan = jalur terpanjang dari sumber
    indeg = {n: len(preds[n]) for n in nodes}
    queue = [n for n in nodes if indeg[n] == 0]
    layer = {n: 0 for n in nodes}
    seen = 0
    while queue:
        u = queue.pop(0)
        seen += 1
        for v in succs[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    if END in layer:  # End selalu di lapisan paling bawah
        layer[END] = max((layer[n] for n in nodes if n != END), default=-1) + 1

    n_layers = max(layer.values()) + 1
    layers = [[] for _ in range(n_layers)]
    for n in nodes:
        layers[layer[n]].append(n)

    # 3) urutan dalam lapisan: sapuan barycenter
    pos = {n: i for lay in layers for i, n in enumerate(lay)}

    def bary(n, neigh):
        ns = [pos[x] for x in neigh[n]]
        return sum(ns) / len(ns) if ns else pos[n]

    for _ in range(sweeps):
        for li in range(1, n_layers):
            layers[li].sort(key=lambda n: (bary(n, preds), pos[n]))
            for i, n in enumerate(layers[li]):
                pos[n] = i
        for li in range(n_layers - 2, -1, -1):
            layers[li].sort(key=lambda n: (bary(n, succs), pos[n]))
            for i, n in enumerate(layers[li]):
                pos[n] = i
    return layers, back
