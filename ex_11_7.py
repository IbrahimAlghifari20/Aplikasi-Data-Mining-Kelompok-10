"""Exercise 11.7 (A-E): jumlah case, cycle time, successful/unsuccessful/canceled.

Prinsip (sesuai instruksi proyek):
- Semua dihitung pada level CASE; case dihitung satu kali walau event pemicu muncul berkali-kali.
- Cycle time dihitung dari SELURUH event case (log tidak difilter pada level event);
  filter hanya memilih case, durasinya tetap durasi penuh.
- C ("contains O_Accepted") dan D ("contains O_Refused") tidak eksklusif.
- E memeriksa EVENT TERAKHIR trace (urutan event pada log), bukan sekadar "pernah ada".
- Nama aktivitas dicocokkan persis pada atribut concept:name, lifecycle apa pun.
"""
from __future__ import annotations

import pandas as pd

from .columns import ACT, CASE, TS
from .overview import case_table
from .results import AnalysisResult, make_result  # noqa: F401

ACCEPTED = "O_Accepted"
REFUSED = "O_Refused"
CANCELLED = "O_Cancelled"


def _missing_warning(df: pd.DataFrame, activity: str) -> list:
    if (df[ACT] == activity).any():
        return []
    msg = f"Aktivitas '{activity}' tidak ditemukan di log ini."
    similar = sorted({str(a) for a in df[ACT].dropna().unique()
                      if str(a).strip().lower() == activity.lower()})
    if similar:
        msg += f" Nama mirip: {', '.join(similar)} (pencocokan persis, huruf besar/kecil berpengaruh)."
    return [msg]


_result = make_result


# ----------------------------------------------------------------- A dan B
def q_a(df: pd.DataFrame, cases: pd.DataFrame) -> AnalysisResult:
    return _result(
        "11.7 A", "Berapa jumlah keseluruhan case?",
        "Jumlah case unik (case ID berbeda) pada seluruh log.",
        cases, cases, with_mean=False)


def q_b(df: pd.DataFrame, cases: pd.DataFrame) -> AnalysisResult:
    return _result(
        "11.7 B", "Berapa rata-rata cycle time seluruh case?",
        "Cycle time case = timestamp event terakhir - event pertama (hari). "
        "Mean atas seluruh case.",
        cases, cases)


# ----------------------------------------------------------------- C dan D
def _contains(df: pd.DataFrame, cases: pd.DataFrame, activity: str):
    hits = df.loc[df[ACT] == activity, [CASE, TS]]
    g = (hits.groupby(CASE, sort=False)[TS]
         .agg(n_occurrences="size", first_occurrence="min")
         .reset_index().rename(columns={CASE: "case_id"}))
    return cases.merge(g, on="case_id", how="inner")


def q_c(df: pd.DataFrame, cases: pd.DataFrame) -> AnalysisResult:
    sel = _contains(df, cases, ACCEPTED)
    return _result(
        "11.7 C", "Berapa successful cases dan rata-rata cycle time-nya?",
        f"Case memuat minimal satu event '{ACCEPTED}' (lifecycle apa pun). "
        "Case dihitung satu kali walau event muncul berkali-kali. "
        "Mean = rata-rata cycle time penuh case terpilih.",
        cases, sel, highlight=(ACCEPTED,), warnings=_missing_warning(df, ACCEPTED))


def q_d(df: pd.DataFrame, cases: pd.DataFrame) -> AnalysisResult:
    sel = _contains(df, cases, REFUSED)
    return _result(
        "11.7 D", "Berapa unsuccessful cases dan rata-rata cycle time-nya?",
        f"Case memuat minimal satu event '{REFUSED}' (lifecycle apa pun). "
        "Tidak eksklusif terhadap C: case boleh lolos C dan D sekaligus.",
        cases, sel, highlight=(REFUSED,), warnings=_missing_warning(df, REFUSED))


# ----------------------------------------------------------------------- E
def q_e(df: pd.DataFrame, cases: pd.DataFrame) -> AnalysisResult:
    last = df.groupby(CASE, sort=False).tail(1)          # event terakhir menurut urutan trace
    hit = last.loc[last[ACT] == CANCELLED, [CASE, ACT, TS]]
    extra = hit.rename(columns={CASE: "case_id", ACT: "last_activity", TS: "last_event_ts"})
    sel = cases.merge(extra, on="case_id", how="inner")

    n_contain = int(df.loc[df[ACT] == CANCELLED, CASE].nunique())
    notes = []
    if n_contain > len(sel):
        notes.append(
            f"{n_contain - len(sel):,} case memuat '{CANCELLED}' tetapi BUKAN sebagai event terakhir, "
            "sehingga tidak dihitung canceled.")
    return _result(
        "11.7 E", "Berapa canceled cases dan rata-rata cycle time-nya?",
        f"Event TERAKHIR pada trace adalah '{CANCELLED}' (urutan event pada log). "
        "Hanya muncul di tengah trace tidak cukup.",
        cases, sel, highlight=(CANCELLED,), notes=notes, warnings=_missing_warning(df, CANCELLED))


# --------------------------------------------------------------- semuanya
def run_all(df: pd.DataFrame, cases: pd.DataFrame | None = None) -> list:
    """Jalankan A-E. `cases` boleh diberikan agar tabel case tidak dihitung ulang."""
    cases = case_table(df) if cases is None else cases
    a, b, c, d, e = (f(df, cases) for f in (q_a, q_b, q_c, q_d, q_e))
    both = set(c.case_ids) & set(d.case_ids)
    msg = (f"{len(both):,} case lolos C dan D sekaligus (memuat O_Accepted dan O_Refused); "
           "C dan D bukan kelompok yang saling lepas.")
    c.notes.append(msg)
    d.notes.append(msg)
    return [a, b, c, d, e]


# ------------------------------------------------------ rincian per case
def classify_case(df: pd.DataFrame, case_id: str) -> dict:
    sub = df[df[CASE] == str(case_id)]
    if sub.empty:
        return {}
    acts = sub[ACT]
    last = acts.iloc[-1]
    return {
        "n_events": int(len(sub)),
        "n_accepted": int((acts == ACCEPTED).sum()),
        "n_refused": int((acts == REFUSED).sum()),
        "n_cancelled": int((acts == CANCELLED).sum()),
        "last_activity": last,
        "successful": bool((acts == ACCEPTED).any()),
        "unsuccessful": bool((acts == REFUSED).any()),
        "canceled": bool(last == CANCELLED),
    }


def describe_case_117(df: pd.DataFrame, case_id: str) -> str:
    c = classify_case(df, case_id)
    if not c:
        return f"Case {case_id} tidak ditemukan."
    yn = lambda b: "YA" if b else "tidak"
    return (
        f"Case {case_id} - {c['n_events']} event\n"
        f"C successful   : {yn(c['successful'])} ({ACCEPTED} muncul {c['n_accepted']}x)\n"
        f"D unsuccessful : {yn(c['unsuccessful'])} ({REFUSED} muncul {c['n_refused']}x)\n"
        f"E canceled     : {yn(c['canceled'])} (event terakhir: {c['last_activity']}; "
        f"{CANCELLED} muncul {c['n_cancelled']}x)"
    )
