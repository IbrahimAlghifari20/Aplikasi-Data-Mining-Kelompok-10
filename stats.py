"""Statistik ringkas untuk grafik: case per bulan dan histogram."""
from __future__ import annotations

import numpy as np
import pandas as pd


def monthly_cases(cases: pd.DataFrame) -> tuple[list[str], list[int]]:
    s = cases["start"].dropna()
    if s.empty:
        return [], []
    months = s.dt.tz_convert(None).dt.to_period("M")
    vc = months.value_counts().sort_index()
    return [str(p) for p in vc.index], [int(v) for v in vc.to_numpy()]


def histogram(values: pd.Series, bins: int = 10, fmt: str = "{:.1f}") -> tuple[list[str], list[int]]:
    v = pd.to_numeric(values, errors="coerce").dropna().to_numpy(dtype=float)
    if v.size == 0:
        return [], []
    if v.min() == v.max():
        return [fmt.format(v.min())], [int(v.size)]
    counts, edges = np.histogram(v, bins=bins)
    labels = [f"{fmt.format(edges[i])}-{fmt.format(edges[i + 1])}" for i in range(len(counts))]
    return labels, [int(c) for c in counts]
