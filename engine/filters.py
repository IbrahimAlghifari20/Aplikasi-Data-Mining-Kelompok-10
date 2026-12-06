"""Filter interaktif ala Disco: waktu, durasi, jumlah event, aktivitas, varian."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .columns import ACT, CASE
from .overview import case_table
from .variants import case_ids_for, variant_table


@dataclass(frozen=True)
class FilterSpec:
    start_from: Optional[pd.Timestamp] = None   # case dimulai pada/setelah
    start_to: Optional[pd.Timestamp] = None     # case dimulai pada/sebelum
    min_days: Optional[float] = None
    max_days: Optional[float] = None
    min_events: Optional[int] = None
    max_events: Optional[int] = None
    activities: tuple = ()
    act_mode: str = "any"                       # any | all | none
    top_variants: Optional[int] = None
    variants: tuple = ()                        # hanya varian (tuple aktivitas) ini

    def is_empty(self) -> bool:
        return self == FilterSpec()

    def describe(self) -> list[str]:
        out = []
        if self.start_from is not None or self.start_to is not None:
            a = "-" if self.start_from is None else str(self.start_from.date())
            b = "-" if self.start_to is None else str(self.start_to.date())
            out.append(f"case dimulai {a} s/d {b}")
        if self.min_days is not None or self.max_days is not None:
            out.append(f"durasi {self.min_days if self.min_days is not None else '-'} s/d "
                       f"{self.max_days if self.max_days is not None else '-'} hari")
        if self.min_events is not None or self.max_events is not None:
            out.append(f"event per case {self.min_events if self.min_events is not None else '-'} s/d "
                       f"{self.max_events if self.max_events is not None else '-'}")
        if self.activities:
            lab = {"any": "memuat salah satu dari", "all": "memuat semua dari", "none": "tidak memuat"}[self.act_mode]
            out.append(f"{lab} {len(self.activities)} aktivitas")
        if self.variants:
            out.append(f"hanya {len(self.variants)} varian terpilih")
        if self.top_variants:
            out.append(f"{self.top_variants} varian teratas")
        return out


def parse_date(text: str, end: bool = False) -> Optional[pd.Timestamp]:
    """'2016-03-01' -> awal hari UTC; end=True -> akhir hari. Kosong -> None. Salah format -> ValueError."""
    text = (text or "").strip()
    if not text:
        return None
    ts = pd.Timestamp(text)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    if end and len(text) <= 10:
        ts = ts + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)
    return ts


def apply_filters(df: pd.DataFrame, spec: FilterSpec) -> pd.DataFrame:
    """Filter bertahap (urutan: waktu/durasi/event -> aktivitas -> varian). Urutan event tidak berubah."""
    if spec.is_empty():
        return df
    cases = case_table(df)
    m = pd.Series(True, index=cases.index)
    if spec.start_from is not None:
        m &= cases["start"] >= spec.start_from
    if spec.start_to is not None:
        m &= cases["start"] <= spec.start_to
    if spec.min_days is not None:
        m &= cases["duration_days"] >= spec.min_days
    if spec.max_days is not None:
        m &= cases["duration_days"] <= spec.max_days
    if spec.min_events is not None:
        m &= cases["n_events"] >= spec.min_events
    if spec.max_events is not None:
        m &= cases["n_events"] <= spec.max_events
    ids = pd.Index(cases.loc[m, "case_id"])
    out = df[df[CASE].isin(ids)]

    if spec.activities and not out.empty:
        acts = list(spec.activities)
        hit = out[out[ACT].isin(acts)]
        if spec.act_mode == "all":
            n = hit.groupby(CASE)[ACT].nunique()
            keep = n.index[n == len(set(acts))]
        elif spec.act_mode == "none":
            keep = pd.Index(out[CASE].unique()).difference(pd.Index(hit[CASE].unique()))
        else:
            keep = pd.Index(hit[CASE].unique())
        out = out[out[CASE].isin(keep)]

    if spec.variants and not out.empty:
        out = out[out[CASE].isin(case_ids_for(out, spec.variants))]

    if spec.top_variants and not out.empty:
        vt = variant_table(out).head(int(spec.top_variants))
        out = out[out[CASE].isin(case_ids_for(out, vt["trace"]))]
    return out.reset_index(drop=True)
