"""Analisis pola proses general-purpose (Outcome/Endpoint, Rework & Resource, Urutan Aktivitas).

Seluruh analisis bekerja dinamis pada event log apa pun berdasarkan pilihan aktivitas,
lifecycle, dan atribut dari dataset yang sedang dimuat (tanpa nama aktivitas hard-coded).
"""
from __future__ import annotations

import pandas as pd

from .columns import ACT, CASE, LC, RES, TS
from .ex_11_15_18 import q_11_15, q_11_18
from .matching import events_at, positions
from .overview import case_table
from .results import AnalysisResult, make_result


def _act_highlighter(activity: str):
    def f(ev: pd.DataFrame) -> pd.Series:
        return ev[ACT].astype(str) == str(activity)
    return f


def _last_act_highlighter(activity: str):
    def f(ev: pd.DataFrame) -> pd.Series:
        m = pd.Series(False, index=ev.index)
        if not ev.empty and str(ev[ACT].iloc[-1]) == str(activity):
            m.iloc[-1] = True
        return m
    return f


def analyze_contains(df: pd.DataFrame, cases: pd.DataFrame, activity: str) -> AnalysisResult:
    """Case yang memuat minimal satu kejadian aktivitas terpilih (lifecycle apa pun)."""
    if not activity:
        raise ValueError("Pilih nama aktivitas terlebih dahulu.")
    pos = positions(df)
    mask = df[ACT].astype(str) == str(activity)
    hits = df.loc[mask, [CASE, TS]]
    g = (hits.groupby(CASE, sort=False)[TS]
         .agg(n_occurrences="size", first_occurrence="min")
         .reset_index().rename(columns={CASE: "case_id"}))
    sel = cases.merge(g, on="case_id", how="inner")

    want = pd.DataFrame({"case_id": df.loc[mask, CASE].astype(str).values, "pos": pos[mask].values})
    ev = events_at(df, pos, want) if not want.empty else None

    return make_result(
        "Contains",
        f"Case memuat '{activity}'",
        f"Case memuat minimal satu event '{activity}' (dihitung 1x per case; cycle time dari log utuh).",
        cases, sel, highlight=(activity,),
        highlighter=_act_highlighter(activity), evidence_events=ev,
    )


def analyze_endpoint(df: pd.DataFrame, cases: pd.DataFrame, activity: str) -> AnalysisResult:
    """Case yang event TERAKHIR pada trace-nya adalah aktivitas terpilih."""
    if not activity:
        raise ValueError("Pilih nama aktivitas terlebih dahulu.")
    pos = positions(df)
    last = df.groupby(CASE, sort=False).tail(1)
    mask_last = last[ACT].astype(str) == str(activity)
    hit = last.loc[mask_last, [CASE, ACT, TS]]
    extra = hit.rename(columns={CASE: "case_id", ACT: "last_activity", TS: "last_event_ts"})
    sel = cases.merge(extra, on="case_id", how="inner")

    n_contain = int(df.loc[df[ACT].astype(str) == str(activity), CASE].nunique())
    notes = []
    if n_contain > len(sel):
        notes.append(
            f"{n_contain - len(sel):,} case memuat '{activity}' di tengah trace tetapi BUKAN sebagai event terakhir."
        )

    want = pd.DataFrame({
        "case_id": hit[CASE].astype(str).values,
        "pos": pos.loc[hit.index].values,
    })
    ev = events_at(df, pos, want) if not want.empty else None

    return make_result(
        "Endpoint",
        f"Case berakhir dengan '{activity}'",
        f"Event TERAKHIR pada trace adalah '{activity}' (berdasarkan urutan trace pada log).",
        cases, sel, highlight=(activity,), notes=notes,
        highlighter=_last_act_highlighter(activity), evidence_events=ev,
    )


def summarize_all_outcomes(df: pd.DataFrame, cases: pd.DataFrame) -> pd.DataFrame:
    """Ringkas statistik Contains & Endpoint untuk setiap aktivitas pada log aktif."""
    cols = ["activity", "cases_contains", "pct_contains", "mean_days_contains",
            "cases_endpoint", "pct_endpoint", "mean_days_endpoint"]
    if df.empty or cases.empty:
        return pd.DataFrame(columns=cols)

    total = len(cases)
    dur_map = cases.set_index("case_id")["duration_days"]

    # Contains per activity
    contains_g = df.drop_duplicates([CASE, ACT]).groupby(ACT, sort=False)[CASE].apply(list)
    # Endpoint per activity
    last = df.groupby(CASE, sort=False).tail(1)
    end_g = last.groupby(ACT, sort=False)[CASE].apply(list)

    acts = sorted(df[ACT].dropna().astype(str).unique())
    rows = []
    for a in acts:
        c_ids = contains_g.get(a, [])
        e_ids = end_g.get(a, [])
        n_c = len(c_ids)
        n_e = len(e_ids)
        m_c = float(dur_map.reindex(c_ids).mean()) if n_c else float("nan")
        m_e = float(dur_map.reindex(e_ids).mean()) if n_e else float("nan")
        rows.append({
            "activity": a,
            "cases_contains": n_c,
            "pct_contains": n_c / total * 100.0,
            "mean_days_contains": m_c,
            "cases_endpoint": n_e,
            "pct_endpoint": n_e / total * 100.0,
            "mean_days_endpoint": m_e,
        })
    out = pd.DataFrame(rows).sort_values(["cases_contains", "activity"], ascending=[False, True]).reset_index(drop=True)
    return out[cols]


def analyze_rework(
    df: pd.DataFrame,
    cases: pd.DataFrame,
    activity: str,
    min_count: int = 2,
    lifecycle_filter: str = "complete",
) -> list[AnalysisResult]:
    """Analisis pengulangan aktivitas (Rework) dan pengulangan oleh resource yang sama."""
    if not activity:
        raise ValueError("Pilih nama aktivitas terlebih dahulu.")
    if min_count < 1:
        raise ValueError("Minimal pengulangan harus >= 1.")

    lc = (lifecycle_filter or "").strip()
    if lc.lower() in ("", "semua", "(semua)"):
        # Hitung semua kemunculan aktivitas tanpa memfilter lifecycle
        df_use = df.drop(columns=[LC]) if LC in df.columns else df
        r_all = q_11_15(df_use, cases, activity=activity, n=min_count)
        r_res = q_11_18(df_use, cases, activity=activity, n=min_count)
        r_all.code = "Rework"
        r_all.question = f"Case dengan '{activity}' berulang >= {min_count}x (semua lifecycle)"
        r_all.rule = f"Case memuat >= {min_count} kejadian '{activity}' (semua lifecycle)."
        r_all.warnings = [w for w in r_all.warnings if "lifecycle:transition" not in w]
        r_res.code = "Same Resource"
        r_res.question = f"Case dengan '{activity}' >= {min_count}x oleh resource sama"
        r_res.rule = f"Case memuat >= {min_count} kejadian '{activity}' oleh resource identik (resource kosong diabaikan)."
        r_res.warnings = [w for w in r_res.warnings if "lifecycle:transition" not in w]
        return [r_all, r_res]

    if lc.lower() == "complete":
        r_all = q_11_15(df, cases, activity=activity, n=min_count)
        r_res = q_11_18(df, cases, activity=activity, n=min_count)
        r_all.code = "Rework (Complete)"
        r_all.question = f"Case dengan '{activity}' selesai (complete) >= {min_count}x"
        r_res.code = "Same Resource"
        r_res.question = f"Case dengan '{activity}' selesai >= {min_count}x oleh resource sama"
        return [r_all, r_res]

    # Lifecycle spesifik lainnya: normalisasi sementara ke kolom sementara agar seragam
    tmp = df.copy()
    if LC in tmp.columns:
        target_cf = lc.casefold()
        tmp[LC] = tmp[LC].apply(
            lambda v: "complete" if (pd.notna(v) and str(v).strip().casefold() == target_cf) else "__other__"
        )
    r_all = q_11_15(tmp, cases, activity=activity, n=min_count)
    r_res = q_11_18(tmp, cases, activity=activity, n=min_count)
    r_all.code = f"Rework ({lc})"
    r_all.question = f"Case dengan '{activity}' ({lc}) >= {min_count}x"
    r_all.rule = f"Case dengan >= {min_count} kejadian '{activity}' berstatus lifecycle '{lc}'."
    r_res.code = "Same Resource"
    r_res.question = f"Case dengan '{activity}' ({lc}) >= {min_count}x oleh resource sama"
    r_res.rule = f"Case dengan >= {min_count} kejadian '{activity}' ({lc}) oleh resource yang sama."
    return [r_all, r_res]


def analyze_sequence(
    df: pd.DataFrame,
    cases: pd.DataFrame,
    first_act: str,
    second_act: str,
    mode: str = "eventually",
    group_col: str | None = None,
) -> tuple[AnalysisResult, dict]:
    """Analisis urutan aktivitas A diikuti B (eventually i < j atau directly j == i + 1).

    Jika `group_col` dipilih, juga mengembalikan ringkasan apakah A dan B terjadi pada
    nilai atribut grup yang sama atau berbeda.
    """
    if not first_act or not second_act:
        raise ValueError("Pilih Aktivitas Awal dan Aktivitas Lanjutan terlebih dahulu.")

    directly = mode == "directly"
    pos = positions(df)
    cols = [CASE, ACT, TS] + ([group_col] if group_col and group_col in df.columns else [])
    d = df[cols].copy()
    d["pos"] = pos.values

    a_rows = d[d[ACT].astype(str) == str(first_act)]
    b_rows = d[d[ACT].astype(str) == str(second_act)]
    warnings = []
    if a_rows.empty:
        warnings.append(f"Aktivitas '{first_act}' tidak ditemukan di log.")
    if b_rows.empty:
        warnings.append(f"Aktivitas '{second_act}' tidak ditemukan di log.")

    # Cari pasangan pertama valid per case
    matched_records = []
    for cid, sub in d[d[CASE].isin(set(a_rows[CASE]) & set(b_rows[CASE]))].groupby(CASE, sort=False):
        acts = sub[ACT].astype(str).tolist()
        pos_list = sub["pos"].tolist()
        ts_list = sub[TS].tolist()
        grp_list = sub[group_col].tolist() if (group_col and group_col in sub.columns) else None
        found = None
        for i, act_i in enumerate(acts):
            if act_i != str(first_act):
                continue
            if directly:
                if i + 1 < len(acts) and acts[i + 1] == str(second_act):
                    found = (i, i + 1)
                    break
            else:
                for j in range(i + 1, len(acts)):
                    if acts[j] == str(second_act):
                        found = (i, j)
                        break
            if found:
                break
        if found:
            i, j = found
            rec = {
                "case_id": str(cid),
                "first_pos": int(pos_list[i]),
                "first_ts": ts_list[i],
                "second_pos": int(pos_list[j]),
                "second_ts": ts_list[j],
                "events_between": int(pos_list[j] - pos_list[i] - 1),
                "gap_days": float((ts_list[j] - ts_list[i]).total_seconds() / 86400.0)
                if pd.notna(ts_list[i]) and pd.notna(ts_list[j]) else float("nan"),
            }
            if grp_list is not None:
                rec["first_group"] = "" if pd.isna(grp_list[i]) else str(grp_list[i])
                rec["second_group"] = "" if pd.isna(grp_list[j]) else str(grp_list[j])
            matched_records.append(rec)

    extra = pd.DataFrame(matched_records)
    if extra.empty:
        extra = pd.DataFrame(columns=["case_id", "first_pos", "first_ts", "second_pos", "second_ts", "events_between", "gap_days"])
    sel = cases.merge(extra, on="case_id", how="inner")

    def pair_hl(ev: pd.DataFrame) -> pd.Series:
        mask = pd.Series(False, index=ev.index)
        acts = ev[ACT].astype(str).tolist()
        for i, act_i in enumerate(acts):
            if act_i != str(first_act):
                continue
            if directly:
                if i + 1 < len(acts) and acts[i + 1] == str(second_act):
                    mask.iloc[i] = True
                    mask.iloc[i + 1] = True
                    break
            else:
                for j in range(i + 1, len(acts)):
                    if acts[j] == str(second_act):
                        mask.iloc[i] = True
                        mask.iloc[j] = True
                        break
            if mask.any():
                break
        return mask

    want = pd.concat([
        extra[["case_id", "first_pos"]].rename(columns={"first_pos": "pos"}),
        extra[["case_id", "second_pos"]].rename(columns={"second_pos": "pos"}),
    ], ignore_index=True) if not extra.empty else pd.DataFrame(columns=["case_id", "pos"])
    ev = events_at(df, pos, want) if not want.empty else None

    mode_label = "Directly Follows (berurutan langsung)" if directly else "Eventually Follows (i < j)"
    notes = []
    if not extra.empty:
        n_gap = int((extra["events_between"] > 0).sum())
        notes.append(f"{n_gap:,} dari {len(extra):,} pasangan memiliki aktivitas lain di antara '{first_act}' dan '{second_act}'.")
        notes.append(f"Rata-rata jeda waktu antar kedua aktivitas: {extra['gap_days'].mean():.4f} hari.")

    group_info = {"used": False}
    if group_col and not extra.empty and "first_group" in extra.columns:
        valid_g = extra[(extra["first_group"] != "") & (extra["second_group"] != "")]
        n_same = int((valid_g["first_group"] == valid_g["second_group"]).sum())
        n_diff = int((valid_g["first_group"] != valid_g["second_group"]).sum())
        group_info = {
            "used": True,
            "column": group_col,
            "n_valid": len(valid_g),
            "n_same": n_same,
            "n_diff": n_diff,
        }
        notes.append(
            f"Pengelompokan '{group_col}': {n_same:,} kasus pada nilai sama, "
            f"{n_diff:,} kasus pada nilai berbeda (dari {len(valid_g):,} kasus dengan nilai terisi)."
        )

    res = make_result(
        "Sequence",
        f"'{first_act}' -> '{second_act}' ({'Directly' if directly else 'Eventually'})",
        f"Case dengan '{first_act}' diikuti '{second_act}' ({mode_label}). Persentase dihitung terhadap seluruh case aktif.",
        cases, sel, highlight=(first_act, second_act), notes=notes, warnings=warnings,
        highlighter=pair_hl, evidence_events=ev,
    )
    return res, group_info
