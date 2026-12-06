"""Analisis Perbandingan Durasi: Kasus Cepat (< threshold) vs Kasus Lambat (>= threshold).

Bekerja secara general-purpose untuk event log apa pun dengan ambang batas hari
yang dapat ditentukan pengguna.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import pandas as pd

from .columns import ACT, CASE, RES
from .overview import case_table

DEFAULT_THRESHOLD_DAYS = 45.0


@dataclass
class GroupStats:
    name: str
    n_cases: int
    pct_cases: float
    mean_days: float
    median_days: float
    min_days: float
    max_days: float
    mean_events: float
    median_events: float
    n_unique_activities: int
    n_unique_resources: int
    pct_accepted: float = 0.0
    pct_refused: float = 0.0
    pct_cancelled: float = 0.0
    pct_endpoint_cancelled: float = 0.0
    pct_fraud_assess: float = 0.0
    top_activities: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class FastSlowComparison:
    threshold_days: float
    total_cases: int
    fast: GroupStats
    slow: GroupStats
    insights: list[str] = field(default_factory=list)
    available_acts: set[str] = field(default_factory=set)

    def to_dataframe(self) -> pd.DataFrame:
        """Tabel ringkasan perbandingan karakteristik."""
        metric_names = [
            "Jumlah Case",
            "Persentase Case (%)",
            "Rata-rata Durasi (hari)",
            "Median Durasi (hari)",
            "Durasi Min - Maks (hari)",
            "Rata-rata Event per Case",
            "Median Event per Case",
            "Aktivitas Unik dalam Kelompok",
            "Resource Unik dalam Kelompok",
        ]
        fast_vals = [
            f"{self.fast.n_cases:,}",
            f"{self.fast.pct_cases:.2f}%",
            f"{self.fast.mean_days:.4f}",
            f"{self.fast.median_days:.4f}",
            f"{self.fast.min_days:.2f} - {self.fast.max_days:.2f}",
            f"{self.fast.mean_events:.2f}",
            f"{self.fast.median_events:.1f}",
            f"{self.fast.n_unique_activities:,}",
            f"{self.fast.n_unique_resources:,}",
        ]
        slow_vals = [
            f"{self.slow.n_cases:,}",
            f"{self.slow.pct_cases:.2f}%",
            f"{self.slow.mean_days:.4f}",
            f"{self.slow.median_days:.4f}",
            f"{self.slow.min_days:.2f} - {self.slow.max_days:.2f}",
            f"{self.slow.mean_events:.2f}",
            f"{self.slow.median_events:.1f}",
            f"{self.slow.n_unique_activities:,}",
            f"{self.slow.n_unique_resources:,}",
        ]

        # Tambah aktivitas teratas sebagai baris dinamis
        top_names = [a for a, _ in (self.slow.top_activities or self.fast.top_activities)[:3]]
        for act in top_names:
            metric_names.append(f"Frekuensi '{act}' (event)")
            fast_cnt = dict(self.fast.top_activities).get(act, 0)
            slow_cnt = dict(self.slow.top_activities).get(act, 0)
            fast_vals.append(f"{fast_cnt:,}")
            slow_vals.append(f"{slow_cnt:,}")

        return pd.DataFrame({
            "Metrik": metric_names,
            f"Cepat (< {self.threshold_days:g} hr)": fast_vals,
            f"Lambat (>= {self.threshold_days:g} hr)": slow_vals,
        })


def _calc_group_stats(name: str, group_cases: pd.DataFrame, df: pd.DataFrame, total_cases: int) -> GroupStats:
    n = len(group_cases)
    if n == 0:
        return GroupStats(
            name=name, n_cases=0, pct_cases=0.0, mean_days=0.0, median_days=0.0,
            min_days=0.0, max_days=0.0, mean_events=0.0, median_events=0.0,
            n_unique_activities=0, n_unique_resources=0, top_activities=[],
        )

    pct_cases = (n / total_cases * 100) if total_cases > 0 else 0.0
    case_ids = set(group_cases["case_id"])
    sub_df = df[df[CASE].isin(case_ids)]

    def contains_pct(act_name: str) -> float:
        hits = sub_df.loc[sub_df[ACT].astype(str).str.strip().str.lower() == act_name.lower(), CASE].nunique()
        return (hits / n * 100) if n > 0 else 0.0

    last_events = sub_df.groupby(CASE, sort=False).tail(1)
    end_cancelled = int((last_events[ACT] == "O_Cancelled").sum())
    n_res = int(sub_df[RES].dropna().nunique()) if RES in sub_df.columns else 0

    top_counts = sub_df[ACT].value_counts().head(10)
    top_activities = [(str(act), int(cnt)) for act, cnt in top_counts.items()]

    return GroupStats(
        name=name,
        n_cases=n,
        pct_cases=pct_cases,
        mean_days=float(group_cases["duration_days"].mean()),
        median_days=float(group_cases["duration_days"].median()),
        min_days=float(group_cases["duration_days"].min()),
        max_days=float(group_cases["duration_days"].max()),
        mean_events=float(group_cases["n_events"].mean()),
        median_events=float(group_cases["n_events"].median()),
        n_unique_activities=int(sub_df[ACT].nunique()),
        n_unique_resources=n_res,
        pct_accepted=contains_pct("O_Accepted"),
        pct_refused=contains_pct("O_Refused"),
        pct_cancelled=contains_pct("O_Cancelled"),
        pct_endpoint_cancelled=(end_cancelled / n * 100) if n > 0 else 0.0,
        pct_fraud_assess=contains_pct("W_Assess Potential Fraud"),
        top_activities=top_activities,
    )


def compare_fast_slow(
    df: pd.DataFrame,
    cases: pd.DataFrame | None = None,
    threshold_days: float = DEFAULT_THRESHOLD_DAYS,
) -> FastSlowComparison:
    """Bandingkan karakteristik kasus cepat (< threshold) dan kasus lambat (>= threshold)."""
    if cases is None:
        cases = case_table(df)

    total_cases = len(cases)
    fast_cases = cases[cases["duration_days"] < threshold_days].copy()
    slow_cases = cases[cases["duration_days"] >= threshold_days].copy()

    fast_stats = _calc_group_stats("Kasus Cepat", fast_cases, df, total_cases)
    slow_stats = _calc_group_stats("Kasus Lambat", slow_cases, df, total_cases)

    insights = []
    if total_cases > 0:
        insights.append(
            f"Dari total {total_cases:,} case, {fast_stats.n_cases:,} ({fast_stats.pct_cases:.1f}%) "
            f"berdurasi < {threshold_days:g} hari dan {slow_stats.n_cases:,} "
            f"({slow_stats.pct_cases:.1f}%) berdurasi >= {threshold_days:g} hari."
        )
        if slow_stats.n_cases > 0 and fast_stats.n_cases > 0:
            diff_events = slow_stats.mean_events - fast_stats.mean_events
            insights.append(
                f"Kasus lambat rata-rata memiliki {slow_stats.mean_events:.1f} event per case "
                f"({diff_events:+.1f} dibanding kasus cepat yang rata-rata {fast_stats.mean_events:.1f} event), "
                "yang dapat mengindikasikan lebih banyak pengulangan aktivitas atau waktu tunggu."
            )
            insights.append(
                f"Rata-rata durasi: {fast_stats.mean_days:.2f} hari (kelompok cepat) vs "
                f"{slow_stats.mean_days:.2f} hari (kelompok lambat)."
            )

    return FastSlowComparison(
        threshold_days=threshold_days,
        total_cases=total_cases,
        fast=fast_stats,
        slow=slow_stats,
        insights=insights,
        available_acts=set(df[ACT].dropna().astype(str).unique()),
    )
