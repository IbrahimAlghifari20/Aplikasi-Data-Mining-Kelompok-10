"""Fungsi bantu pencocokan nama/lifecycle/resource dan pengambilan event bukti."""
from __future__ import annotations

import pandas as pd

from .columns import ACT, CASE, LC, RES, TS


def norm(value) -> str:
    return str(value).strip().casefold()


def match_activity(df: pd.DataFrame, name: str):
    """Cocokkan nama aktivitas TANPA membedakan huruf besar/kecil dan spasi tepi.

    Mengembalikan (mask baris, daftar nama asli di log yang cocok).
    Dikerjakan pada nilai unik agar cepat untuk log besar.
    """
    target = norm(name)
    names = sorted(str(u) for u in df[ACT].dropna().unique() if norm(u) == target)
    return df[ACT].isin(names), names


def isin_norm(series: pd.Series, target: str) -> pd.Series:
    """True jika nilai (dinormalkan) sama dengan target; mis. lifecycle 'complete'/'COMPLETE'."""
    t = norm(target)
    keep = [u for u in series.dropna().unique() if norm(u) == t]
    return series.isin(keep)


def blank(series: pd.Series) -> pd.Series:
    """True untuk nilai kosong: NaN/None atau string kosong/spasi."""
    return series.isna() | (series.astype(str).str.strip() == "")


def positions(df: pd.DataFrame) -> pd.Series:
    """Posisi event (1, 2, ...) dalam trace, mengikuti urutan baris log."""
    return df.groupby(CASE, sort=False).cumcount() + 1


def _event_columns(df: pd.DataFrame) -> list:
    return [CASE, TS, ACT] + [c for c in (LC, RES) if c in df.columns]


def _tidy(sub: pd.DataFrame) -> pd.DataFrame:
    return sub.rename(columns={CASE: "case_id", TS: "timestamp", ACT: "activity",
                               LC: "lifecycle", RES: "resource"}).reset_index(drop=True)


def event_rows(df: pd.DataFrame, mask: pd.Series, pos: pd.Series) -> pd.DataFrame:
    """Event bukti: baris df yang memenuhi mask, dengan nomor urut `no` dalam trace."""
    sub = df.loc[mask, _event_columns(df)].copy()
    sub.insert(1, "no", pos[mask].values)
    return _tidy(sub)


def events_at(df: pd.DataFrame, pos: pd.Series, want: pd.DataFrame) -> pd.DataFrame:
    """Event bukti pada posisi tertentu; `want` berkolom case_id dan pos."""
    base = df[_event_columns(df)].copy()
    base["pos"] = pos.values
    key = want[["case_id", "pos"]].rename(columns={"case_id": CASE})
    out = base.merge(key, on=[CASE, "pos"], how="inner").sort_values([CASE, "pos"], kind="stable")
    out = out.rename(columns={"pos": "no"})
    cols = [CASE, "no", TS, ACT] + [c for c in (LC, RES) if c in out.columns]
    return _tidy(out[cols])
