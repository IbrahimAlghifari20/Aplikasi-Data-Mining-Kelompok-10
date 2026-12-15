"""Unit test 11.22 + ekspor + laporan."""
import os
import pandas as pd
import pytest

from engine import ex_11_15_18, ex_11_22 as ex, ex_11_7
from engine.columns import ACT, CASE, LC, RES, TS
from engine.export import export_all, events_frame
from engine.overview import case_table
from engine.report import build_html


def mk(rows):
    full = [tuple(r) + ("complete", "u1")[len(r) - 3:] for r in rows]
    df = pd.DataFrame(full, columns=[CASE, ACT, TS, LC, RES])
    df[TS] = pd.to_datetime(df[TS], utc=True)
    return df


def run(df):
    return ex.run_all(df, case_table(df))[0]


def test_cancelled_lalu_aktivitas_lain_lalu_accepted_lolos_tidak_bersebelahan():
    df = mk([("c1", "O_Cancelled", "2026-01-01"), ("c1", "A_X", "2026-01-02"),
             ("c1", "A_Y", "2026-01-03"), ("c1", "O_Accepted", "2026-01-05")])
    r = run(df)
    assert r.case_ids == ["c1"]
    e = r.evidence.iloc[0]
    assert (e["cancelled_pos"], e["accepted_pos"], e["events_between"]) == (1, 4, 2)
    assert e["gap_days"] == pytest.approx(4.0)
    assert any("1 dari 1 pasangan" in n for n in r.notes)


def test_accepted_mendahului_cancelled_tanpa_accepted_sesudahnya_tidak_lolos():
    df = mk([("c1", "O_Accepted", "2026-01-01"), ("c1", "O_Cancelled", "2026-01-02")])
    r = run(df)
    assert r.n_cases == 0
    assert any("tidak pernah muncul setelah" in n for n in r.notes)


def test_bersebelahan_juga_lolos_dan_case_dihitung_sekali():
    df = mk([("c1", "O_Cancelled", "2026-01-01"), ("c1", "O_Accepted", "2026-01-02"),
             ("c1", "O_Cancelled", "2026-01-03"), ("c1", "O_Accepted", "2026-01-04")])
    r = run(df)
    assert r.n_cases == 1 and r.evidence.iloc[0]["events_between"] == 0
    assert r.evidence.iloc[0]["n_cancelled"] == 2


def test_accepted_cancelled_accepted_lolos():
    df = mk([("c1", "O_Accepted", "2026-01-01"), ("c1", "O_Cancelled", "2026-01-02"),
             ("c1", "O_Accepted", "2026-01-03")])
    r = run(df)
    assert r.case_ids == ["c1"] and r.evidence.iloc[0]["accepted_pos"] == 3


def test_persentase_dan_denominator():
    df = mk([("c1", "O_Cancelled", "2026-01-01"), ("c1", "O_Accepted", "2026-01-02"),
             ("c2", "X", "2026-01-01"), ("c3", "X", "2026-01-01"), ("c4", "X", "2026-01-01")])
    r = run(df)
    assert (r.n_cases, r.denominator, r.percent) == (1, 4, 25.0)


def test_berbeda_dari_11_7_e():
    df = mk([("c1", "O_Cancelled", "2026-01-01"), ("c1", "O_Accepted", "2026-01-02"),
             ("c1", "O_Cancelled", "2026-01-03"),                       # berakhir Cancelled DAN lolos 11.22
             ("c2", "O_Accepted", "2026-01-01"), ("c2", "O_Cancelled", "2026-01-02")])  # E ya, 11.22 tidak
    cases = case_table(df)
    e = ex_11_7.q_e(df, cases)
    r = ex.q_11_22(df, cases)
    assert e.case_ids == ["c1", "c2"] and r.case_ids == ["c1"]


def test_timestamp_sama_mengikuti_urutan_trace():
    df = mk([("c1", "O_Cancelled", "2026-01-01"), ("c1", "O_Accepted", "2026-01-01"),   # urut benar
             ("c2", "O_Accepted", "2026-01-01"), ("c2", "O_Cancelled", "2026-01-01")])  # urut terbalik
    assert run(df).case_ids == ["c1"]


def test_aktivitas_tidak_ada_peringatan():
    r = run(mk([("c1", "X", "2026-01-01")]))
    assert r.n_cases == 0 and len(r.warnings) == 2


def test_highlighter_dan_describe_konsisten_dengan_hasil_vektor():
    df = mk([("c1", "A", "2026-01-01"), ("c1", "O_Cancelled", "2026-01-02"), ("c1", "B", "2026-01-03"),
             ("c1", "O_Accepted", "2026-01-04"),
             ("c2", "O_Accepted", "2026-01-01"), ("c2", "O_Cancelled", "2026-01-02")])
    r = run(df)
    ev = df[df[CASE] == "c1"].reset_index(drop=True)[[TS, ACT, LC, RES]]
    assert r.highlighter(ev).tolist() == [False, True, False, True]
    assert r.evidence_events["no"].tolist() == [2, 4]
    assert "LOLOS 11.22" in ex.describe_case_1122(df, "c1") and "tidak bersebelahan" in ex.describe_case_1122(df, "c1")
    assert "TIDAK lolos" in ex.describe_case_1122(df, "c2")
    # semua case: highlighter per-case harus sepakat dengan hasil vektor
    for cid, sub in df.groupby(CASE):
        any_hit = r.highlighter(sub.reset_index(drop=True)[[TS, ACT, LC, RES]]).any()
        assert any_hit == (cid in r.case_ids)


# ------------------------------------------------------- ekspor + laporan
def _all_results():
    df = mk([("c1", "O_Cancelled", "2026-01-01"), ("c1", "O_Accepted", "2026-01-02"),
             ("c1", "W_Assess Potential Fraud", "2026-01-03"), ("c1", "W_Assess Potential Fraud", "2026-01-04"),
             ("c2", "O_Refused", "2026-01-01")])
    cases = case_table(df)
    return (ex_11_7.run_all(df, cases) + ex_11_15_18.run_all(df, cases) + ex.run_all(df, cases))


def test_delapan_butir_dan_ekspor_semua(tmp_path):
    results = _all_results()
    assert [r.code for r in results] == ["11.7 A", "11.7 B", "11.7 C", "11.7 D", "11.7 E", "11.15", "11.18", "11.22"]
    files = export_all(results, str(tmp_path / "out"))
    names = {os.path.basename(f) for f in files}
    assert "ringkasan_jawaban.csv" in names and "case_11_22.csv" in names and "bukti_event_11_22.csv" in names
    assert len(pd.read_csv(tmp_path / "out" / "ringkasan_jawaban.csv")) == 8
    ev = pd.read_csv(tmp_path / "out" / "bukti_event_11_15.csv", dtype=str)
    assert ev["kode"].unique().tolist() == ["11.15"] and len(ev) == 2


def test_events_frame_kosong_aman():
    r = _all_results()[0]            # 11.7 A tidak punya bukti event
    assert events_frame(r).empty


def test_laporan_html_memuat_hasil_dan_meng_escape():
    results = _all_results()
    html = build_html(results, {"File": "<script>x</script>.xes", "Jumlah case": 2})
    assert "11.22" in html and "Aturan/filter" in html
    assert "<script>" not in html and "&lt;script&gt;" in html


# ----------------------------------------------- Analisis Tambahan Section 7.3
def test_offer_level_tanpa_kolom_offer():
    df = mk([("c1", "O_Cancelled", "2026-01-01"), ("c1", "O_Accepted", "2026-01-02")])
    info = ex.analyze_offer_level(df)
    assert not info["available"]
    assert "tidak ditemukan" in info["reason"]


def test_offer_level_dengan_kolom_offer():
    df = mk([
        ("c1", "O_Cancelled", "2026-01-01"),
        ("c1", "O_Accepted", "2026-01-02"),
        ("c2", "O_Cancelled", "2026-01-03"),
        ("c2", "O_Accepted", "2026-01-04"),
        ("c3", "O_Accepted", "2026-01-05"),
    ])
    # Tambahkan kolom OfferID:
    # c1: Cancelled pada Offer_1, Accepted pada Offer_2 (offer berbeda)
    # c2: Cancelled pada Offer_3, Accepted pada Offer_3 (offer sama)
    # c3: Accepted pada Offer_4
    df["OfferID"] = ["Offer_1", "Offer_2", "Offer_3", "Offer_3", "Offer_4"]

    info = ex.analyze_offer_level(df)
    assert info["available"]
    assert info["n_unique_offers"] == 4
    assert info["total_case_pairs"] == 2
    assert info["diff_offer_cases"] == 1
    assert info["same_offer_cases"] == 1
    assert info["n_same_offer"] == 1

    desc1 = ex.describe_case_1122(df, "c1")
    assert "OFFER BERBEDA" in desc1 and "Offer_1" in desc1 and "Offer_2" in desc1
    desc2 = ex.describe_case_1122(df, "c2")
    assert "OFFER SAMA" in desc2 and "Offer_3" in desc2

