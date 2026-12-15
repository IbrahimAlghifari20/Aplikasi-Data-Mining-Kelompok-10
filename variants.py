"""Variant explorer: jalur (urutan aktivitas) unik beserta frekuensi dan durasi."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .columns import ACT, CASE
from .overview import case_table

ARROW = " \u2192 "


def case_traces(df: pd.DataFrame) -> pd.Series:
    """Index = case id, nilai = tuple aktivitas sesuai urutan baris di log."""
    d = df.dropna(subset=[ACT])
    return d.groupby(CASE, sort=False)[ACT].agg(lambda s: tuple(str(x) for x in s))


def variant_table(df: pd.DataFrame, cases: pd.DataFrame | None = None) -> pd.DataFrame:
    """Satu baris per varian, urut dari yang paling sering."""
    cols = ["no", "n_cases", "pct", "cum_pct", "n_steps", "mean_days", "median_days", "trace", "trace_text"]
    traces = case_traces(df)
    if traces.empty:
        return pd.DataFrame(columns=cols)
    cases = case_table(df) if cases is None else cases
    dur = cases.set_index("case_id")["duration_days"].reindex(traces.index).to_numpy(dtype=float)

    groups: dict = {}
    for i, tr in enumerate(traces.to_numpy(dtype=object)):
        groups.setdefault(tr, []).append(i)

    rows = []
    for tr, idx in groups.items():
        d = dur[idx]
        d = d[~np.isnan(d)]
        rows.append({
            "n_cases": len(idx), "n_steps": len(tr),
            "mean_days": float(d.mean()) if d.size else float("nan"),
            "median_days": float(np.median(d)) if d.size else float("nan"),
            "trace": tr, "trace_text": ARROW.join(tr),
        })
    out = pd.DataFrame(rows).sort_values(["n_cases", "trace_text"], ascending=[False, True], kind="stable")
    out = out.reset_index(drop=True)
    total = int(out["n_cases"].sum())
    out["pct"] = out["n_cases"] / total * 100.0
    out["cum_pct"] = out["pct"].cumsum()
    out.insert(0, "no", range(1, len(out) + 1))
    return out[cols]


def case_ids_for(df: pd.DataFrame, traces_wanted) -> pd.Index:
    """Case id yang urutan aktivitasnya sama dengan salah satu trace pada traces_wanted."""
    want = {tuple(t) for t in traces_wanted}
    tr = case_traces(df)
    return tr.index[[t in want for t in tr.to_numpy(dtype=object)]]
