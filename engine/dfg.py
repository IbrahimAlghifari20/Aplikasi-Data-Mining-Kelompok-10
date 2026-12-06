"""Directly-follows graph (peta proses) dengan penyederhanaan ala slider Disco."""
from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from .columns import ACT, CASE, LC, TS

START = "\u25b6 Start"
END = "\u25a0 End"
EDGE_COLS = ["src", "dst", "count", "n_cases", "mean_sec", "median_sec"]


@dataclass
class Dfg:
    nodes: pd.DataFrame   # activity, n_events, n_cases
    edges: pd.DataFrame   # src, dst, count, n_cases, mean_sec (termasuk busur START/END)
    n_cases: int
    total_nodes: int = 0
    total_edges: int = 0

    @property
    def empty(self) -> bool:
        return self.nodes.empty


def _only_complete(df: pd.DataFrame) -> pd.DataFrame:
    if LC not in df.columns:
        return df
    lc = df[LC].astype(str).str.strip().str.casefold()
    return df[df[LC].isna() | (lc == "complete")]


def build_dfg(df: pd.DataFrame, only_complete: bool = False) -> Dfg:
    d = _only_complete(df) if only_complete else df
    d = d.loc[d[ACT].notna(), [CASE, ACT, TS]].copy()
    d[ACT] = d[ACT].astype(str)
    if d.empty:
        empty_nodes = pd.DataFrame(columns=["activity", "n_events", "n_cases"])
        return Dfg(empty_nodes, pd.DataFrame(columns=EDGE_COLS), 0)

    g = d.groupby(CASE, sort=False)
    d["nxt"] = g[ACT].shift(-1)
    d["nts"] = g[TS].shift(-1)
    e = d[d["nxt"].notna()].copy()
    e["delta"] = (e["nts"] - e[TS]).dt.total_seconds()
    edges = (e.groupby([ACT, "nxt"], sort=False)
             .agg(count=("delta", "size"), n_cases=(CASE, "nunique"),
                  mean_sec=("delta", "mean"), median_sec=("delta", "median"))
             .reset_index().rename(columns={ACT: "src", "nxt": "dst"}))

    first = g.head(1)[ACT].value_counts()
    last = g.tail(1)[ACT].value_counts()
    start = pd.DataFrame({"src": START, "dst": first.index.astype(str), "count": first.to_numpy(),
                          "n_cases": first.to_numpy(), "mean_sec": float("nan"), "median_sec": float("nan")})
    end = pd.DataFrame({"src": last.index.astype(str), "dst": END, "count": last.to_numpy(),
                        "n_cases": last.to_numpy(), "mean_sec": float("nan"), "median_sec": float("nan")})
    edges = pd.concat([edges, start, end], ignore_index=True)[EDGE_COLS]

    nodes = (d.groupby(ACT, sort=False).agg(n_events=(CASE, "size"), n_cases=(CASE, "nunique"))
             .reset_index().rename(columns={ACT: "activity"})
             .sort_values(["n_events", "activity"], ascending=[False, True]).reset_index(drop=True))
    return Dfg(nodes, edges, int(d[CASE].nunique()), len(nodes), len(edges))


def simplify(dfg: Dfg, act_pct: float = 100.0, path_pct: float = 100.0, max_nodes: int = 60) -> Dfg:
    """Pertahankan aktivitas paling sering (act_pct %) lalu jalur paling sering (path_pct %).

    Tiap aktivitas yang dipertahankan selalu masih punya minimal satu busur masuk dan satu keluar
    (yang terkuat), sehingga peta tidak terpecah menjadi simpul yatim.
    """
    if dfg.empty:
        return dfg
    n = len(dfg.nodes)
    k = min(max_nodes, max(1, math.ceil(n * max(0.0, min(100.0, act_pct)) / 100.0)))
    keep = set(dfg.nodes["activity"].head(k))
    allowed = keep | {START, END}
    nodes = dfg.nodes[dfg.nodes["activity"].isin(keep)].reset_index(drop=True)
    e = dfg.edges[dfg.edges["src"].isin(allowed) & dfg.edges["dst"].isin(allowed)].reset_index(drop=True)
    if e.empty:
        return Dfg(nodes, e, dfg.n_cases, dfg.total_nodes, dfg.total_edges)

    m = max(1, math.ceil(len(e) * max(0.0, min(100.0, path_pct)) / 100.0))
    order = e.sort_values(["count", "src", "dst"], ascending=[False, True, True], kind="stable")
    chosen = set(order.index[:m])
    real = e[(e["src"] != e["dst"])]
    for node in keep:
        inc = real[real["dst"] == node]
        out = real[real["src"] == node]
        if not inc.empty:
            chosen.add(int(inc["count"].idxmax()))
        if not out.empty:
            chosen.add(int(out["count"].idxmax()))
    sel = e.loc[sorted(chosen)].reset_index(drop=True)
    return Dfg(nodes, sel, dfg.n_cases, dfg.total_nodes, dfg.total_edges)


def format_duration(sec: float) -> str:
    """Durasi ringkas: 45 dtk, 12 mnt, 3.5 jam, 2.1 hr."""
    if sec is None or (isinstance(sec, float) and math.isnan(sec)):
        return "-"
    if sec < 60:
        return f"{sec:.0f} dtk"
    if sec < 3600:
        return f"{sec / 60:.1f} mnt"
    if sec < 86400:
        return f"{sec / 3600:.1f} jam"
    return f"{sec / 86400:.1f} hr"
