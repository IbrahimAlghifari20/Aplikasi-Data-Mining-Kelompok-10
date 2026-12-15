"""Filter interaktif ala Disco: waktu, durasi, jumlah event, aktivitas, varian."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

import pandas as pd

from .columns import ACT, CASE, LC
from .overview import case_table
from .timezones import local_start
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

    tz: str = "asli"                            # asli | UTC | +07:00 | Asia/Jakarta
    lifecycles: tuple = ()                      # level event
    prefixes: tuple = ()                        # level event
    keep_activities: tuple = ()                 # level event
    attr: str = ""                              # atribut case
    attr_min: Optional[float] = None
    attr_max: Optional[float] = None
    attr_values: tuple = ()
    starts: tuple = ()
    ends: tuple = ()

    def is_empty(self) -> bool:
        return replace(self, tz="asli") == FilterSpec()

    def describe(self) -> list[str]:
        out = []
        if self.lifecycles:
            out.append("lifecycle: " + ", ".join(self.lifecycles))
        if self.prefixes:
            out.append("event berawalan " + ", ".join(self.prefixes))
        if self.keep_activities:
            out.append(f"hanya event dari {len(self.keep_activities)} aktivitas")
        if self.attr:
            cond = ", ".join(self.attr_values) if self.attr_values else (
                f"{'-' if self.attr_min is None else self.attr_min} s/d {'-' if self.attr_max is None else self.attr_max}")
            out.append(f"{self.attr}: {cond}")
        if self.starts:
            out.append("start: " + ", ".join(self.starts))
        if self.ends:
            out.append("end: " + ", ".join(self.ends))
        if self.start_from is not None or self.start_to is not None:
            a = "-" if self.start_from is None else str(self.start_from.date())
            b = "-" if self.start_to is None else str(self.start_to.date())
            out.append(f"case dimulai {a} s/d {b} (zona {self.tz})")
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
    """'2016-03' atau '2016-03-01' -> waktu lokal tanpa zona. end=True -> akhir bulan/hari."""
    text = (text or "").strip()
    if not text:
        return None
    ts = pd.Timestamp(text)
    if ts.tzinfo is not None:
        ts = ts.tz_localize(None)
    if end and len(text) <= 7:
        ts = ts + pd.offsets.MonthBegin(1) - pd.Timedelta(nanoseconds=1)
    elif end and len(text) <= 10:
        ts = ts + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)
    return ts


def case_attributes(df: pd.DataFrame) -> list:
    """Kolom bernilai tetap per case (awalan 'case:' atau terdeteksi, mis. dari CSV)."""
    skip = {CASE, ACT, "time:timestamp"}
    cols = [c for c in df.columns if c not in skip and not str(c).startswith("@@")]
    named = [c for c in cols if str(c).startswith("case:")]
    rest = [c for c in cols if c not in named]
    if rest:
        n = df.groupby(CASE, sort=False)[rest].nunique().max()
        named += [c for c in rest if n[c] <= 1]
    return named


def _event_and_case_filters(df: pd.DataFrame, spec: FilterSpec) -> pd.DataFrame:
    if spec.lifecycles and LC in df.columns:
        want = [x.casefold() for x in spec.lifecycles]
        df = df[df[LC].astype(str).str.casefold().isin(want)]
    if spec.prefixes:
        df = df[df[ACT].astype(str).str.startswith(tuple(spec.prefixes))]
    if spec.keep_activities:
        df = df[df[ACT].isin(spec.keep_activities)]
    if spec.attr and spec.attr in df.columns and not df.empty:
        col = df[spec.attr]
        if spec.attr_values:
            ok = col.astype(str).str.strip().str.casefold().isin([v.casefold() for v in spec.attr_values])
        else:
            num = pd.to_numeric(col, errors="coerce")
            ok = num.notna()
            if spec.attr_min is not None:
                ok &= num >= spec.attr_min
            if spec.attr_max is not None:
                ok &= num <= spec.attr_max
        df = df[df[CASE].isin(df.loc[ok, CASE].unique())]
    for wanted, which in ((spec.starts, "first"), (spec.ends, "last")):
        if wanted and not df.empty:
            g = df.drop_duplicates(CASE, keep=which)
            df = df[df[CASE].isin(g.loc[g[ACT].isin(wanted), CASE])]
    return df


def apply_filters(df: pd.DataFrame, spec: FilterSpec) -> pd.DataFrame:
    """Urutan: event -> atribut/start/end -> waktu/durasi/event -> aktivitas -> varian."""
    if spec.is_empty():
        return df
    df = _event_and_case_filters(df, spec)
    if df.empty:
        return df
    cases = case_table(df)
    m = pd.Series(True, index=cases.index)
    if spec.start_from is not None or spec.start_to is not None:
        local = local_start(df, cases, spec.tz)
        if spec.start_from is not None:
            m &= local >= spec.start_from
        if spec.start_to is not None:
            m &= local <= spec.start_to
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
