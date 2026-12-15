"""F02 - Statistik dasar event log dan tabel case."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .columns import ACT, CASE, LC, RES, TS

SECONDS_PER_DAY = 86400.0


def case_table(df: pd.DataFrame) -> pd.DataFrame:
    """Satu baris per case: jumlah event, waktu awal/akhir, durasi (hari).

    Durasi = timestamp event terakhir - timestamp event pertama, dihitung dari
    SELURUH event case (tidak ada event yang dibuang sebelumnya).
    """
    g = df.groupby(CASE, sort=False)
    t = pd.DataFrame({
        "n_events": g.size(),
        "start": g[TS].min(),
        "end": g[TS].max(),
    })
    t["duration_days"] = (t["end"] - t["start"]).dt.total_seconds() / SECONDS_PER_DAY
    t = t.reset_index().rename(columns={CASE: "case_id"})
    return t


def activity_frequency(df: pd.DataFrame) -> pd.DataFrame:
    """Frekuensi tiap aktivitas: jumlah event dan jumlah case yang memuatnya."""
    ev = df.groupby(ACT).size().rename("n_events")
    cs = df.groupby(ACT)[CASE].nunique().rename("n_cases")
    out = pd.concat([ev, cs], axis=1).reset_index()
    out = out.rename(columns={ACT: "activity"})
    return out.sort_values(["n_events", "activity"], ascending=[False, True]).reset_index(drop=True)


def resource_frequency(df: pd.DataFrame) -> pd.DataFrame:
    """Frekuensi tiap resource: jumlah event, persentase event, dan jumlah case."""
    cols = ["resource", "n_events", "pct_events", "n_cases"]
    if RES not in df.columns or df.empty:
        return pd.DataFrame(columns=cols)
    sub = df[df[RES].notna() & (df[RES].astype(str).str.strip() != "")]
    if sub.empty:
        return pd.DataFrame(columns=cols)
    ev = sub.groupby(RES).size().rename("n_events")
    cs = sub.groupby(RES)[CASE].nunique().rename("n_cases")
    out = pd.concat([ev, cs], axis=1).reset_index().rename(columns={RES: "resource"})
    total = int(len(df)) or 1
    out["pct_events"] = out["n_events"] / total * 100.0
    out = out.sort_values(["n_events", "resource"], ascending=[False, True]).reset_index(drop=True)
    return out[cols]


def format_days(days: float) -> str:
    """Contoh: 21.9348 hari (21 hari 22 jam 26 menit)."""
    if days is None or pd.isna(days):
        return "-"
    total_min = int(round(days * 24 * 60))
    d, rem = divmod(total_min, 24 * 60)
    h, m = divmod(rem, 60)
    return f"{days:.4f} hari ({d} hari {h} jam {m} menit)"


@dataclass
class Overview:
    n_cases: int
    n_events: int
    n_activities: int
    first_ts: pd.Timestamp
    last_ts: pd.Timestamp
    mean_cycle_days: float
    median_cycle_days: float
    min_cycle_days: float
    max_cycle_days: float
    lifecycle_values: list[str]
    n_resources: int
    n_cases_bad_duration: int  # case tanpa timestamp valid


def build_overview(df: pd.DataFrame, cases: pd.DataFrame | None = None) -> Overview:
    cases = case_table(df) if cases is None else cases
    d = cases["duration_days"]
    lifecycle = (
        sorted(df[LC].dropna().astype(str).unique().tolist()) if LC in df.columns else []
    )
    n_res = int(df[RES].dropna().nunique()) if RES in df.columns else 0
    return Overview(
        n_cases=int(len(cases)),
        n_events=int(len(df)),
        n_activities=int(df[ACT].nunique()),
        first_ts=df[TS].min(),
        last_ts=df[TS].max(),
        mean_cycle_days=float(d.mean()),
        median_cycle_days=float(d.median()),
        min_cycle_days=float(d.min()),
        max_cycle_days=float(d.max()),
        lifecycle_values=lifecycle,
        n_resources=n_res,
        n_cases_bad_duration=int(d.isna().sum()),
    )


def case_events(df: pd.DataFrame, case_id: str) -> pd.DataFrame:
    """Rincian event satu case dalam urutan trace (timestamp, aktivitas, lifecycle, resource)."""
    sub = df[df[CASE] == str(case_id)]
    cols = [c for c in (TS, ACT, LC, RES) if c in sub.columns]
    out = sub[cols].reset_index(drop=True)
    out.insert(0, "no", range(1, len(out) + 1))
    return out
