"""Exercise 11.15 dan 11.18 - pengulangan aktivitas selesai (complete) dan resource yang sama.

Definisi:
- Complete occurrence : event aktivitas target dengan lifecycle:transition = 'complete'
  (tanpa membedakan huruf besar/kecil). schedule/start/suspend/resume/ate_abort TIDAK dihitung.
  Jika log tidak punya atribut lifecycle, semua kejadian dianggap complete (diberi peringatan).
- 11.15 : case dengan >= n complete occurrence aktivitas target (default n = 2).
- 11.18 : case dengan >= n complete occurrence aktivitas target oleh resource YANG SAMA.
          Resource kosong/None tidak pernah dianggap sama dengan resource lain (atau sesama kosong).
- Nama aktivitas dicocokkan tanpa membedakan huruf besar/kecil (soal menulis
  'W_Assess Potential Fraud'; pada data BPIC17 bisa tertulis berbeda kapitalisasinya).
"""
from __future__ import annotations

import difflib

import pandas as pd

from .columns import ACT, CASE, LC, RES, TS
from .matching import blank, event_rows, isin_norm, match_activity, positions
from .overview import case_table
from .results import make_result

ACTIVITY = "W_Assess Potential Fraud"
MIN_COMPLETE = 2

COMPLETE_RULE = ("Complete occurrence = event dengan lifecycle:transition 'complete' "
                 "(tanpa membedakan huruf besar/kecil); schedule/start/suspend/resume/ate_abort tidak dihitung.")


def _prepare(df: pd.DataFrame, activity: str):
    mask, names = match_activity(df, activity)
    has_lc = LC in df.columns
    comp = isin_norm(df[LC], "complete") if has_lc else pd.Series(True, index=df.index)
    notes, warnings = [], []

    if not names:
        msg = f"Aktivitas '{activity}' tidak ditemukan di log ini."
        close = difflib.get_close_matches(
            activity, [str(u) for u in df[ACT].dropna().unique()], n=3, cutoff=0.6)
        if close:
            msg += f" Aktivitas mirip: {', '.join(close)}."
        warnings.append(msg)
    else:
        if names != [activity]:
            notes.append(f"Nama aktivitas pada log: {', '.join(names)} "
                         "(dicocokkan tanpa membedakan huruf besar/kecil).")
        if has_lc:
            counts = df.loc[mask, LC].fillna("(kosong)").value_counts()
            notes.append("Lifecycle yang ditemukan pada aktivitas ini: "
                         + ", ".join(f"{k}={v:,}" for k, v in counts.items()) + ".")
    if not has_lc:
        warnings.append("Atribut lifecycle:transition tidak ada di log: semua kejadian aktivitas "
                        "dianggap complete, sehingga hasil bisa berbeda dari definisi soal.")
    return mask, comp, names, has_lc, notes, warnings


def _highlight_complete(names, has_lc):
    def f(ev: pd.DataFrame) -> pd.Series:
        m = ev[ACT].isin(names)
        if has_lc:
            m = m & ev[LC].astype(str).str.strip().str.casefold().eq("complete")
        return m
    return f


def _highlight_same_resource(names, has_lc, n):
    base = _highlight_complete(names, has_lc)

    def f(ev: pd.DataFrame) -> pd.Series:
        m = base(ev)
        if RES not in ev.columns:
            return m & False
        ok = m & ~blank(ev[RES])
        counts = ev[ok].groupby(RES).size()
        return ok & (ev[RES].map(counts).fillna(0) >= n)
    return f


# ---------------------------------------------------------------- 11.15
def q_11_15(df, cases, activity: str = ACTIVITY, n: int = MIN_COMPLETE):
    mask, comp, names, has_lc, notes, warnings = _prepare(df, activity)
    n_all = df[mask].groupby(CASE, sort=False).size().rename("n_all")
    evc = df[mask & comp]
    g = evc.groupby(CASE, sort=False)[TS].agg(n_complete="size", first_complete="min", last_complete="max")
    g = g[g["n_complete"] >= n]

    extra = g.join(n_all).reset_index().rename(columns={CASE: "case_id"})
    extra["n_other_lifecycle"] = extra["n_all"] - extra["n_complete"]
    extra = extra.drop(columns="n_all")
    if RES in df.columns and len(extra):
        sub = evc[evc[CASE].isin(extra["case_id"])]
        res = (sub.groupby(CASE, sort=False)[RES]
               .agg(lambda s: ", ".join("(kosong)" if pd.isna(v) or str(v).strip() == "" else str(v)
                                        for v in s))
               .rename("resources_complete").reset_index().rename(columns={CASE: "case_id"}))
        extra = extra.merge(res, on="case_id", how="left")
    sel = cases.merge(extra, on="case_id", how="inner")

    n_any = int((n_all >= n).sum())
    if n_any > len(sel):
        notes.append(f"{n_any - len(sel):,} case memiliki >= {n} kejadian aktivitas ini (lifecycle apa pun) "
                     f"tetapi kurang dari {n} berstatus complete; tidak dihitung.")

    pos = positions(df)
    ids = set(sel["case_id"])
    ev = event_rows(df, mask & comp & df[CASE].isin(ids), pos)
    return make_result(
        "11.15", f"Berapa case dengan {activity} selesai minimal {n}x?",
        f"Case dengan >= {n} complete occurrence aktivitas '{activity}'. {COMPLETE_RULE}",
        cases, sel, highlight=tuple(names), notes=notes, warnings=warnings,
        highlighter=_highlight_complete(names, has_lc), evidence_events=ev)


# ---------------------------------------------------------------- 11.18
def q_11_18(df, cases, activity: str = ACTIVITY, n: int = MIN_COMPLETE):
    mask, comp, names, has_lc, notes, warnings = _prepare(df, activity)
    rule = (f"Case dengan >= {n} complete occurrence aktivitas '{activity}' oleh resource yang identik "
            f"dalam satu case. Resource kosong tidak dianggap sama. {COMPLETE_RULE}")
    question = f"Berapa case dengan aktivitas tersebut selesai minimal {n}x oleh resource yang sama?"

    if RES not in df.columns:
        warnings.append("Atribut org:resource tidak ada di log: 11.18 tidak dapat dihitung.")
        return make_result("11.18", question, rule, cases, cases.iloc[0:0], warnings=warnings,
                           notes=notes, highlight=tuple(names))

    evc = df[mask & comp]
    valid = ~blank(evc[RES])
    n_blank = int((~valid).sum())
    if n_blank:
        notes.append(f"{n_blank:,} kejadian complete tidak memiliki resource (kosong); "
                     "tidak dianggap resource yang sama.")
    grp = evc[valid].groupby([CASE, RES], sort=False).size().rename("n").reset_index()
    hit = grp[grp["n"] >= n]

    total = evc.groupby(CASE, sort=False).size()
    per_case: dict = {}
    for case, res, k in hit.itertuples(index=False, name=None):
        per_case.setdefault(case, []).append((str(res), int(k)))
    rows = [{"case_id": c,
             "n_complete": int(total[c]),
             "resources_same": "; ".join(f"{r} ({k}x)" for r, k in lst),
             "max_by_one_resource": max(k for _, k in lst)} for c, lst in per_case.items()]
    extra = pd.DataFrame(rows, columns=["case_id", "n_complete", "resources_same", "max_by_one_resource"])
    sel = cases.merge(extra, on="case_id", how="inner")

    pos = positions(df)
    if hit.empty:
        ev = event_rows(df, pd.Series(False, index=df.index), pos)
    else:
        keys = pd.MultiIndex.from_frame(evc.loc[valid, [CASE, RES]])
        ok = keys.isin(pd.MultiIndex.from_frame(hit[[CASE, RES]]))
        m = pd.Series(False, index=df.index)
        m.loc[evc.index[valid][ok]] = True
        ev = event_rows(df, m, pos)
    return make_result(
        "11.18", question, rule, cases, sel, highlight=tuple(names), notes=notes, warnings=warnings,
        highlighter=_highlight_same_resource(names, has_lc, n), evidence_events=ev)


def run_all(df, cases=None, activity: str = ACTIVITY, n: int = MIN_COMPLETE) -> list:
    cases = case_table(df) if cases is None else cases
    a = q_11_15(df, cases, activity, n)
    b = q_11_18(df, cases, activity, n)
    only = len(set(a.case_ids) - set(b.case_ids))
    msg = (f"{only:,} case lolos 11.15 tetapi tidak lolos 11.18 (>= {n} complete, namun tidak dari "
           "resource yang sama atau resource kosong); 11.18 selalu merupakan himpunan bagian 11.15.")
    a.notes.append(msg)
    b.notes.append(msg)
    return [a, b]


def describe_case_1518(df: pd.DataFrame, case_id: str, activity: str = ACTIVITY) -> str:
    sub = df[df[CASE] == str(case_id)]
    if sub.empty:
        return f"Case {case_id} tidak ditemukan."
    mask, _ = match_activity(sub, activity)
    occ = sub[mask]
    lines = [f"Case {case_id} - {len(sub)} event; kejadian '{activity}': {len(occ)}"]
    if occ.empty:
        return "\n".join(lines)
    if LC in occ.columns:
        counts = occ[LC].fillna("(kosong)").value_counts()
        lines.append("Lifecycle: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
        comp = isin_norm(occ[LC], "complete")
    else:
        comp = pd.Series(True, index=occ.index)
    lines.append(f"Complete occurrence: {int(comp.sum())}")
    if RES in occ.columns:
        res = occ.loc[comp, RES].map(lambda v: "(kosong)" if pd.isna(v) or str(v).strip() == "" else str(v))
        if len(res):
            lines.append("Complete per resource: "
                         + ", ".join(f"{k}={v}" for k, v in res.value_counts().items()))
    return "\n".join(lines)
