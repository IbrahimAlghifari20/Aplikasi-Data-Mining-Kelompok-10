"""Struktur hasil analisis yang dipakai bersama semua latihan (11.7, 11.15, 11.18, 11.22)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

import pandas as pd


@dataclass
class AnalysisResult:
    code: str                      # contoh: "11.7 C"
    question: str                  # pertanyaan singkat
    rule: str                      # aturan/filter yang dipakai (ditampilkan & diekspor)
    n_cases: int                   # jumlah case lolos
    denominator: int               # jumlah seluruh case pada log aktif
    mean_days: Optional[float]     # mean cycle time case lolos (hari); None jika tidak relevan/kosong
    evidence: pd.DataFrame         # satu baris per case lolos; kolom pertama 'case_id'
    highlight: tuple = ()          # nama aktivitas yang disorot pada rincian case
    notes: list = field(default_factory=list)      # catatan interpretasi
    warnings: list = field(default_factory=list)   # peringatan data (mis. aktivitas tidak ada)
    # bukti tingkat event (satu baris per event bukti, semua case terpilih); untuk ekspor
    evidence_events: Optional[pd.DataFrame] = None
    # fungsi (DataFrame event satu case) -> Series bool: event mana yang disorot sebagai bukti
    highlighter: Optional[Callable] = None

    @property
    def percent(self) -> Optional[float]:
        return self.n_cases / self.denominator * 100 if self.denominator else None

    @property
    def case_ids(self) -> list:
        if "case_id" not in self.evidence.columns:
            return []
        return self.evidence["case_id"].astype(str).tolist()


def make_result(code, question, rule, cases, sel, with_mean=True, highlight=(),
                notes=None, warnings=None, highlighter=None, evidence_events=None) -> AnalysisResult:
    """Bangun AnalysisResult dari tabel case (`cases`) dan subset terpilih (`sel`)."""
    mean = None
    if with_mean and len(sel):
        m = sel["duration_days"].mean()
        mean = None if pd.isna(m) else float(m)
    return AnalysisResult(
        code=code, question=question, rule=rule,
        n_cases=int(len(sel)), denominator=int(len(cases)), mean_days=mean,
        evidence=sel.reset_index(drop=True), highlight=tuple(highlight),
        notes=notes or [], warnings=warnings or [],
        evidence_events=evidence_events, highlighter=highlighter,
    )
