"""Ekspor CSV: ringkasan jawaban, daftar case terpilih, bukti event."""
from __future__ import annotations

import os
import re

import pandas as pd

from .results import AnalysisResult


def safe_name(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "_", text).strip("_")


def summary_frame(results: list) -> pd.DataFrame:
    rows = []
    for r in results:
        rows.append({
            "kode": r.code,
            "pertanyaan": r.question,
            "aturan_filter": r.rule,
            "jumlah_case": r.n_cases,
            "denominator_case": r.denominator,
            "persentase_dari_total": None if r.percent is None else round(r.percent, 4),
            "mean_cycle_time_hari": None if r.mean_days is None else round(r.mean_days, 4),
            "catatan": " | ".join(r.notes + r.warnings),
        })
    return pd.DataFrame(rows)


def export_summary_csv(results: list, path: str) -> None:
    summary_frame(results).to_csv(path, index=False, encoding="utf-8-sig")


def cases_frame(result: AnalysisResult) -> pd.DataFrame:
    out = result.evidence.copy()
    out.insert(0, "kode", result.code)
    return out


def export_cases_csv(result: AnalysisResult, path: str) -> None:
    cases_frame(result).to_csv(path, index=False, encoding="utf-8-sig")


def events_frame(result: AnalysisResult) -> pd.DataFrame:
    ev = result.evidence_events
    out = pd.DataFrame() if ev is None else ev.copy()
    out.insert(0, "kode", result.code) if not out.empty else None
    return out


def export_events_csv(result: AnalysisResult, path: str) -> None:
    events_frame(result).to_csv(path, index=False, encoding="utf-8-sig")


def export_all(results: list, folder: str) -> list:
    """Tulis ringkasan, daftar case tiap butir, dan bukti event ke `folder`. Mengembalikan daftar path."""
    os.makedirs(folder, exist_ok=True)
    written = []
    p = os.path.join(folder, "ringkasan_jawaban.csv")
    export_summary_csv(results, p)
    written.append(p)
    for r in results:
        p = os.path.join(folder, f"case_{safe_name(r.code)}.csv")
        export_cases_csv(r, p)
        written.append(p)
        if r.evidence_events is not None and not r.evidence_events.empty:
            p = os.path.join(folder, f"bukti_event_{safe_name(r.code)}.csv")
            export_events_csv(r, p)
            written.append(p)
    return written
