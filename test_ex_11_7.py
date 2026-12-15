"""Unit test Exercise 11.7 - skenario tepi dari tabel pengujian PDF (hal. 6)."""
import pandas as pd
import pytest

from engine import ex_11_7 as ex
from engine.columns import ACT, CASE, LC, RES, TS
from engine.export import cases_frame, export_cases_csv, export_summary_csv, summary_frame
from engine.overview import case_table


def mk(rows):
    """rows: (case, activity, timestamp[, lifecycle, resource]) -> urutan baris = urutan trace."""
    full = [tuple(r) + ("complete", "u1")[len(r) - 3:] for r in rows]
    df = pd.DataFrame(full, columns=[CASE, ACT, TS, LC, RES])
    df[TS] = pd.to_datetime(df[TS], utc=True)
    return df


def run(df):
    return {r.code: r for r in ex.run_all(df, case_table(df))}


# ---------------------------------------------------------------- A dan B
def test_a_jumlah_case_unik():
    df = mk([("c1", "X", "2026-01-01"), ("c1", "Y", "2026-01-02"), ("c2", "X", "2026-01-01")])
    r = run(df)["11.7 A"]
    assert r.n_cases == 2 == df[CASE].nunique()
    assert r.denominator == 2 and r.mean_days is None


def test_b_mean_cycle_time_hari():
    df = mk([("c1", "X", "2026-01-01"), ("c1", "Y", "2026-01-05"),      # 4 hari
             ("c2", "X", "2026-01-01"), ("c2", "Y", "2026-01-03"),      # 2 hari
             ("c3", "X", "2026-01-09")])                                # 0 hari
    assert run(df)["11.7 B"].mean_days == pytest.approx(2.0)


# ------------------------------------------------------------------- C
def test_c_accepted_dua_kali_dihitung_satu_case():
    df = mk([("c1", "O_Accepted", "2026-01-01"), ("c1", "O_Accepted", "2026-01-02"),
             ("c2", "X", "2026-01-01")])
    c = run(df)["11.7 C"]
    assert c.n_cases == 1 and c.case_ids == ["c1"]
    assert c.evidence["n_occurrences"].tolist() == [2]


def test_c_cycle_time_dihitung_dari_log_utuh_bukan_event_terfilter():
    df = mk([("c1", "A_Create", "2026-01-01"), ("c1", "O_Accepted", "2026-01-03"),
             ("c1", "A_Other", "2026-01-11"),                                    # durasi penuh 10 hari
             ("c2", "A_Create", "2026-01-01"), ("c2", "O_Refused", "2026-01-05")])
    c = run(df)["11.7 C"]
    assert c.mean_days == pytest.approx(10.0)    # bukan 2 hari (antara Create dan Accepted)


# ------------------------------------------------------------------- D
def test_case_refused_dan_accepted_lolos_c_dan_d():
    df = mk([("c1", "O_Refused", "2026-01-01"), ("c1", "O_Accepted", "2026-01-02"),
             ("c2", "O_Accepted", "2026-01-01")])
    r = run(df)
    assert r["11.7 C"].case_ids == ["c1", "c2"]
    assert r["11.7 D"].case_ids == ["c1"]
    assert any("1 case lolos C dan D" in n for n in r["11.7 D"].notes)


# ------------------------------------------------------------------- E
def test_e_cancelled_di_tengah_bukan_canceled():
    df = mk([("c1", "O_Cancelled", "2026-01-01"), ("c1", "A_Other", "2026-01-02")])
    e = run(df)["11.7 E"]
    assert e.n_cases == 0 and e.mean_days is None
    assert any("BUKAN sebagai event terakhir" in n for n in e.notes)


def test_e_cancelled_di_akhir_dan_dua_kali_dihitung_sekali():
    df = mk([("c1", "A_Create", "2026-01-01"), ("c1", "O_Cancelled", "2026-01-04"),
             ("c2", "O_Cancelled", "2026-01-01"), ("c2", "O_Cancelled", "2026-01-02"),
             ("c3", "O_Cancelled", "2026-01-01"), ("c3", "O_Accepted", "2026-01-02")])
    e = run(df)["11.7 E"]
    assert e.case_ids == ["c1", "c2"]
    assert e.mean_days == pytest.approx((3 + 1) / 2)


def test_e_timestamp_sama_mengikuti_urutan_trace():
    df = mk([("c1", "X", "2026-01-01"), ("c1", "O_Cancelled", "2026-01-01"),     # Cancelled terakhir
             ("c2", "O_Cancelled", "2026-01-01"), ("c2", "X", "2026-01-01")])    # X terakhir
    assert run(df)["11.7 E"].case_ids == ["c1"]


# ------------------------------------------------------------- tepi lain
def test_kelompok_kosong_tidak_error():
    df = mk([("c1", "X", "2026-01-01")])
    r = run(df)
    for code in ("11.7 C", "11.7 D", "11.7 E"):
        assert r[code].n_cases == 0 and r[code].mean_days is None
        assert r[code].percent == 0.0


def test_aktivitas_tidak_ada_memberi_peringatan_dan_saran_nama():
    df = mk([("c1", "o_accepted", "2026-01-01")])
    c = run(df)["11.7 C"]
    assert c.n_cases == 0
    assert "o_accepted" in c.warnings[0]


def test_persentase_dan_denominator():
    df = mk([("c1", "O_Accepted", "2026-01-01"), ("c2", "X", "2026-01-01"),
             ("c3", "X", "2026-01-01"), ("c4", "X", "2026-01-01")])
    c = run(df)["11.7 C"]
    assert (c.n_cases, c.denominator, c.percent) == (1, 4, 25.0)


def test_lifecycle_apa_pun_dihitung_contains():
    df = mk([("c1", "O_Accepted", "2026-01-01", "schedule", "u1")])
    assert run(df)["11.7 C"].n_cases == 1


def test_run_all_urutan_kode():
    df = mk([("c1", "X", "2026-01-01")])
    assert [r.code for r in ex.run_all(df)] == [
        "11.7 A", "11.7 B", "11.7 C", "11.7 D", "11.7 E"]


# ------------------------------------------------------- rincian & ekspor
def test_describe_case():
    df = mk([("c1", "O_Refused", "2026-01-01"), ("c1", "O_Accepted", "2026-01-02"),
             ("c1", "O_Accepted", "2026-01-03"), ("c1", "O_Cancelled", "2026-01-04")])
    txt = ex.describe_case_117(df, "c1")
    assert "successful   : YA (O_Accepted muncul 2x)" in txt
    assert "unsuccessful : YA" in txt
    assert "canceled     : YA" in txt
    assert "tidak ditemukan" in ex.describe_case_117(df, "zzz")


def test_export_csv(tmp_path):
    df = mk([("c1", "O_Accepted", "2026-01-01"), ("c1", "X", "2026-01-03"), ("c2", "X", "2026-01-01")])
    results = ex.run_all(df)
    s = summary_frame(results)
    assert list(s["kode"]) == ["11.7 A", "11.7 B", "11.7 C", "11.7 D", "11.7 E"]
    assert s.loc[s["kode"] == "11.7 C", "denominator_case"].iloc[0] == 2
    assert s["aturan_filter"].str.len().min() > 10         # aturan selalu disebut

    p1, p2 = tmp_path / "ringkasan.csv", tmp_path / "case.csv"
    export_summary_csv(results, str(p1))
    export_cases_csv(results[2], str(p2))
    back = pd.read_csv(p2)
    assert back["case_id"].tolist() == ["c1"] and back["kode"].iloc[0] == "11.7 C"
    assert len(pd.read_csv(p1)) == 5
    assert cases_frame(results[2]).columns[0] == "kode"
