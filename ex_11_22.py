"""Exercise 11.22 - O_Cancelled yang kemudian diikuti O_Accepted (eventually follows).

Definisi: case lolos jika ada pasangan posisi i < j dalam trace sehingga event i adalah
O_Cancelled dan event j adalah O_Accepted. Kedua event TIDAK harus bersebelahan, dan lifecycle
tidak dibatasi. Dihitung pada level case (satu case dihitung sekali). Persentase = jumlah case
lolos / seluruh case pada log aktif x 100%. Urutan = urutan event pada trace (log).
Berbeda dari 11.7 E, yang hanya memeriksa event TERAKHIR.
"""
from __future__ import annotations

import pandas as pd

from .columns import ACT, CASE, TS
from .matching import events_at, positions
from .overview import case_table
from .results import make_result

CANCELLED = "O_Cancelled"
ACCEPTED = "O_Accepted"


def _pair_positions(acts: list):
    """Posisi (1-based) pasangan pertama O_Cancelled -> O_Accepted; None jika tidak ada."""
    try:
        c = acts.index(CANCELLED)
    except ValueError:
        return None
    for j in range(c + 1, len(acts)):
        if acts[j] == ACCEPTED:
            return c + 1, j + 1
    return None


def pair_highlighter(ev: pd.DataFrame) -> pd.Series:
    """Tandai dua event pasangan bukti pada trace satu case."""
    mask = pd.Series(False, index=ev.index)
    pair = _pair_positions(ev[ACT].tolist())
    if pair:
        mask.iloc[pair[0] - 1] = True
        mask.iloc[pair[1] - 1] = True
    return mask


def q_11_22(df: pd.DataFrame, cases: pd.DataFrame):
    pos = positions(df)
    d = df[[CASE, ACT, TS]].copy()
    d["pos"] = pos.values
    canc = d[d[ACT] == CANCELLED]
    acc = d[d[ACT] == ACCEPTED]
    warnings = []
    for name, part in ((CANCELLED, canc), (ACCEPTED, acc)):
        if part.empty:
            warnings.append(f"Aktivitas '{name}' tidak ditemukan di log ini.")

    first_c = (canc.drop_duplicates(CASE)[[CASE, "pos", TS]]
               .rename(columns={"pos": "cancelled_pos", TS: "cancelled_ts"}))
    pairs = acc[[CASE, "pos", TS]].merge(first_c, on=CASE, how="inner")
    after = (pairs[pairs["pos"] > pairs["cancelled_pos"]]
             .sort_values("pos", kind="stable").drop_duplicates(CASE)
             .rename(columns={"pos": "accepted_pos", TS: "accepted_ts"}))
    extra = after[[CASE, "cancelled_pos", "cancelled_ts", "accepted_pos", "accepted_ts"]] \
        .rename(columns={CASE: "case_id"}).reset_index(drop=True)
    extra["events_between"] = extra["accepted_pos"] - extra["cancelled_pos"] - 1
    extra["gap_days"] = (extra["accepted_ts"] - extra["cancelled_ts"]).dt.total_seconds() / 86400
    extra["n_cancelled"] = extra["case_id"].map(canc.groupby(CASE).size())
    extra["n_accepted"] = extra["case_id"].map(acc.groupby(CASE).size())
    sel = cases.merge(extra, on="case_id", how="inner")

    notes = []
    n_both = len(set(canc[CASE]) & set(acc[CASE]))
    if n_both > len(sel):
        notes.append(f"{n_both - len(sel):,} case memuat O_Cancelled dan O_Accepted, tetapi O_Accepted "
                     "tidak pernah muncul setelah O_Cancelled; tidak dihitung.")
    n_gap = int((extra["events_between"] > 0).sum())
    notes.append(f"{n_gap:,} dari {len(extra):,} pasangan memiliki event lain di antara O_Cancelled dan "
                 "O_Accepted (tidak bersebelahan tetap dihitung).")

    want = pd.concat([
        extra[["case_id", "cancelled_pos"]].rename(columns={"cancelled_pos": "pos"}),
        extra[["case_id", "accepted_pos"]].rename(columns={"accepted_pos": "pos"}),
    ], ignore_index=True)
    ev = events_at(df, pos, want)

    return make_result(
        "11.22", "Adakah O_Cancelled yang kemudian diikuti O_Accepted? Berapa persentase case-nya?",
        f"Case dengan pasangan posisi i < j: event i = '{CANCELLED}' dan event j = '{ACCEPTED}' "
        "(tidak harus bersebelahan; lifecycle apa pun). Persentase = jumlah case lolos / seluruh case "
        "aktif x 100%.",
        cases, sel, highlight=(CANCELLED, ACCEPTED), notes=notes, warnings=warnings,
        highlighter=pair_highlighter, evidence_events=ev)


def run_all(df: pd.DataFrame, cases: pd.DataFrame | None = None) -> list:
    cases = case_table(df) if cases is None else cases
    return [q_11_22(df, cases)]


def describe_case_1122(df: pd.DataFrame, case_id: str) -> str:
    sub = df[df[CASE] == str(case_id)]
    if sub.empty:
        return f"Case {case_id} tidak ditemukan."
    acts = sub[ACT].tolist()
    head = f"Case {case_id} - {len(sub)} event"
    pair = _pair_positions(acts)
    if not pair:
        return (f"{head}\nTIDAK lolos 11.22: tidak ada O_Accepted setelah O_Cancelled "
                f"({CANCELLED} {acts.count(CANCELLED)}x, {ACCEPTED} {acts.count(ACCEPTED)}x).")
    c, a = pair
    ts = sub[TS].tolist()
    between = a - c - 1
    jarak = "bersebelahan" if between == 0 else f"{between} event di antaranya, tidak bersebelahan"
    res_str = f"{head}\nLOLOS 11.22: {CANCELLED} #{c} ({ts[c - 1]}) -> {ACCEPTED} #{a} ({ts[a - 1]}); {jarak}."
    
    # Keterangan tambahan level offer ID jika kolom tersedia (Section 7.3)
    offer_col = find_offer_column(sub)
    if offer_col and offer_col in sub.columns:
        c_off = str(sub.iloc[c - 1].get(offer_col, "")).strip()
        a_off = str(sub.iloc[a - 1].get(offer_col, "")).strip()
        if c_off or a_off:
            same = "OFFER SAMA" if c_off == a_off else "OFFER BERBEDA (penawaran baru)"
            res_str += f"\n[Analisis Tambahan Section 7.3] Offer Cancelled: '{c_off}', Offer Accepted: '{a_off}' ({same})."
    return res_str


def find_offer_column(df: pd.DataFrame) -> str | None:
    """Cari kolom yang merepresentasikan Offer ID (atribut BPIC17)."""
    for col in df.columns:
        clean = str(col).strip().lower().replace(":", "_").replace(" ", "_")
        if clean in ("offerid", "case_offerid", "offer_id", "offer"):
            return col
    for col in df.columns:
        if "offerid" in str(col).lower():
            return col
    return None


def analyze_offer_level(df: pd.DataFrame) -> dict:
    """Analisis tambahan level Offer ID sesuai ketentuan Section 7.3 panduan proyek.
    
    Meneliti apakah urutan O_Cancelled -> O_Accepted terjadi pada offer yang sama
    atau penawaran (offer) yang berbeda dalam satu case aplikasi pinjaman.
    """
    offer_col = find_offer_column(df)
    if not offer_col:
        return {
            "available": False,
            "reason": "Atribut OfferID tidak ditemukan pada dataset ini.",
            "notes": [
                "Analisis level Offer ID memerlukan atribut OfferID.",
                "Pada BPIC17 lengkap, satu aplikasi pinjaman (case) dapat memuat beberapa offer penawaran."
            ]
        }

    sub = df[[CASE, ACT, TS, offer_col]].copy()
    sub = sub[sub[offer_col].notna() & (sub[offer_col].astype(str).str.strip() != "")]
    if sub.empty:
        return {
            "available": False,
            "reason": f"Kolom '{offer_col}' ditemukan tetapi nilainya kosong.",
            "notes": []
        }

    n_unique_offers = int(sub[offer_col].nunique())

    # 1. Level offer tunggal: apakah satu offer pernah Cancelled lalu Accepted?
    canc_ev = sub[sub[ACT] == CANCELLED]
    acc_ev = sub[sub[ACT] == ACCEPTED]

    first_c_offer = (canc_ev.drop_duplicates(offer_col)[[offer_col, TS]]
                     .rename(columns={TS: "canc_ts"}))
    pairs_same_offer = acc_ev[[offer_col, TS]].merge(first_c_offer, on=offer_col, how="inner")
    same_offer_hits = pairs_same_offer[pairs_same_offer[TS] > pairs_same_offer["canc_ts"]]
    n_same_offer = int(same_offer_hits[offer_col].nunique())

    # 2. Level case lolos 11.22: apakah Cancelled dan Accepted berasal dari offer sama atau beda?
    pos = positions(df)
    d = df[[CASE, ACT, TS, offer_col]].copy()
    d["pos"] = pos.values
    d_canc = d[d[ACT] == CANCELLED]
    d_acc = d[d[ACT] == ACCEPTED]

    first_c = (d_canc.drop_duplicates(CASE)[[CASE, "pos", TS, offer_col]]
               .rename(columns={"pos": "c_pos", TS: "c_ts", offer_col: "c_offer"}))
    pairs_case = d_acc[[CASE, "pos", TS, offer_col]].merge(first_c, on=CASE, how="inner")
    after_case = (pairs_case[pairs_case["pos"] > pairs_case["c_pos"]]
                  .sort_values("pos", kind="stable").drop_duplicates(CASE)
                  .rename(columns={"pos": "a_pos", TS: "a_ts", offer_col: "a_offer"}))

    total_case_pairs = int(len(after_case))
    diff_offer_cases = int((after_case["c_offer"] != after_case["a_offer"]).sum())
    same_offer_cases = int((after_case["c_offer"] == after_case["a_offer"]).sum())

    pct_diff = (diff_offer_cases / total_case_pairs * 100) if total_case_pairs > 0 else 0.0
    pct_same = (same_offer_cases / total_case_pairs * 100) if total_case_pairs > 0 else 0.0

    notes = [
        f"Ditemukan kolom '{offer_col}' dengan {n_unique_offers:,} Offer ID unik.",
        f"Di level offer tunggal: ada {n_same_offer:,} offer di mana offer yang sama dibatalkan lalu diterima.",
        f"Dari {total_case_pairs:,} case yang lolos Exercise 11.22:",
        f"  • {diff_offer_cases:,} case ({pct_diff:.2f}%) terjadi pada OFFER BERBEDA (penawaran pertama dibatalkan, penawaran revisi diterima).",
        f"  • {same_offer_cases:,} case ({pct_same:.2f}%) terjadi pada OFFER YANG SAMA.",
        "Penjelasan Section 7.3: Pada BPIC17, fenomena O_Cancelled mendahului O_Accepted terjadi "
        "karena satu aplikasi memuat negosiasi multi-offer (offer sebelumnya dibatalkan untuk menerbitkan offer baru yang disetujui)."
    ]

    return {
        "available": True,
        "offer_column": offer_col,
        "n_unique_offers": n_unique_offers,
        "n_same_offer": n_same_offer,
        "total_case_pairs": total_case_pairs,
        "diff_offer_cases": diff_offer_cases,
        "same_offer_cases": same_offer_cases,
        "notes": notes,
        "details_df": after_case
    }
