"""Unit test 11.15 / 11.18 - skenario tepi dari tabel pengujian PDF (hal. 6)."""
import pandas as pd
import pytest

from engine import ex_11_15_18 as ex
from engine.columns import ACT, CASE, LC, RES, TS
from engine.overview import case_table

A = "W_Assess Potential Fraud"


def mk(rows):
    """rows: (case, activity, ts, lifecycle, resource)"""
    df = pd.DataFrame(rows, columns=[CASE, ACT, TS, LC, RES])
    df[TS] = pd.to_datetime(df[TS], utc=True)
    return df


def run(df, **kw):
    r15, r18 = ex.run_all(df, case_table(df), **kw)
    return r15, r18


def test_dijadwalkan_dua_kali_complete_sekali_tidak_lolos():
    df = mk([("c1", A, "2026-01-01", "schedule", None), ("c1", A, "2026-01-02", "schedule", None),
             ("c1", A, "2026-01-03", "complete", "u1")])
    r15, r18 = run(df)
    assert r15.n_cases == 0 and r18.n_cases == 0
    assert any("kurang dari 2 berstatus complete" in n for n in r15.notes)


def test_dua_complete_resource_berbeda_lolos_1115_bukan_1118():
    df = mk([("c1", A, "2026-01-01", "complete", "u1"), ("c1", A, "2026-01-02", "complete", "u2")])
    r15, r18 = run(df)
    assert r15.case_ids == ["c1"] and r18.n_cases == 0
    assert any("1 case lolos 11.15 tetapi tidak lolos 11.18" in n for n in r18.notes)


def test_dua_complete_resource_sama_lolos_keduanya():
    df = mk([("c1", A, "2026-01-01", "complete", "u1"), ("c1", A, "2026-01-02", "complete", "u1")])
    r15, r18 = run(df)
    assert r15.case_ids == ["c1"] and r18.case_ids == ["c1"]
    assert r18.evidence["resources_same"].tolist() == ["u1 (2x)"]
    assert r15.evidence["n_complete"].tolist() == [2]


def test_resource_kosong_tidak_dianggap_sama():
    df = mk([("c1", A, "2026-01-01", "complete", None), ("c1", A, "2026-01-02", "complete", None),
             ("c2", A, "2026-01-01", "complete", ""), ("c2", A, "2026-01-02", "complete", "  ")])
    r15, r18 = run(df)
    assert r15.n_cases == 2 and r18.n_cases == 0
    assert any("kosong" in n for n in r18.notes)


def test_lifecycle_dan_nama_aktivitas_tidak_sensitif_huruf():
    df = mk([("c1", "W_Assess potential fraud", "2026-01-01", "COMPLETE", "u1"),
             ("c1", "W_Assess potential fraud", "2026-01-02", "Complete", "u1")])
    r15, r18 = run(df)
    assert r15.n_cases == 1 and r18.n_cases == 1
    assert any("W_Assess potential fraud" in n for n in r15.notes)   # nama asli dilaporkan


def test_resource_campuran_sebagian_sama():
    df = mk([("c1", A, "2026-01-01", "complete", "u1"), ("c1", A, "2026-01-02", "complete", "u2"),
             ("c1", A, "2026-01-03", "complete", "u2"),
             ("c2", A, "2026-01-01", "complete", "u1"), ("c2", A, "2026-01-02", "complete", "u2")])
    r15, r18 = run(df)
    assert r15.case_ids == ["c1", "c2"] and r18.case_ids == ["c1"]
    assert r18.evidence["resources_same"].tolist() == ["u2 (2x)"]
    assert r18.evidence["max_by_one_resource"].tolist() == [2]
    assert set(r18.case_ids) <= set(r15.case_ids)


def test_parameter_minimal_tiga():
    df = mk([("c1", A, "2026-01-01", "complete", "u1"), ("c1", A, "2026-01-02", "complete", "u1"),
             ("c2", A, "2026-01-01", "complete", "u1"), ("c2", A, "2026-01-02", "complete", "u1"),
             ("c2", A, "2026-01-03", "complete", "u1")])
    r15, r18 = run(df, n=3)
    assert r15.case_ids == ["c2"] and r18.case_ids == ["c2"]


def test_aktivitas_lain_tidak_dihitung():
    df = mk([("c1", "W_Other", "2026-01-01", "complete", "u1"), ("c1", "W_Other", "2026-01-02", "complete", "u1")])
    r15, _ = run(df)
    assert r15.n_cases == 0 and "tidak ditemukan" in r15.warnings[0]


def test_tanpa_lifecycle_peringatan_dan_hitung_semua():
    df = mk([("c1", A, "2026-01-01", "complete", "u1"), ("c1", A, "2026-01-02", "complete", "u1")]).drop(columns=[LC])
    r15, r18 = run(df)
    assert r15.n_cases == 1 and any("lifecycle" in w for w in r15.warnings)


def test_tanpa_resource_1118_tidak_dihitung():
    df = mk([("c1", A, "2026-01-01", "complete", "u1"), ("c1", A, "2026-01-02", "complete", "u1")]).drop(columns=[RES])
    r15, r18 = run(df)
    assert r15.n_cases == 1 and r18.n_cases == 0 and any("org:resource" in w for w in r18.warnings)


def test_case_dihitung_sekali_walau_banyak_pasangan():
    df = mk([("c1", A, "2026-01-0%d" % i, "complete", "u1") for i in range(1, 6)])
    r15, r18 = run(df)
    assert r15.n_cases == 1 and r18.n_cases == 1 and r18.denominator == 1


def test_cycle_time_penuh_bukan_dari_event_terfilter():
    df = mk([("c1", "A_Create", "2026-01-01", "complete", "u1"),
             ("c1", A, "2026-01-03", "complete", "u1"), ("c1", A, "2026-01-04", "complete", "u1"),
             ("c1", "A_End", "2026-01-11", "complete", "u1")])
    r15, _ = run(df)
    assert r15.mean_days == pytest.approx(10.0)


def test_bukti_event_dan_highlighter():
    df = mk([("c1", A, "2026-01-01", "schedule", None), ("c1", A, "2026-01-02", "complete", "u1"),
             ("c1", "X", "2026-01-03", "complete", "u1"), ("c1", A, "2026-01-04", "complete", "u1"),
             ("c1", A, "2026-01-05", "complete", "u2")])
    r15, r18 = run(df)
    assert r15.evidence_events["no"].tolist() == [2, 4, 5]          # hanya complete
    assert r18.evidence_events["no"].tolist() == [2, 4]             # hanya resource u1 (2x)
    assert r18.evidence_events["resource"].tolist() == ["u1", "u1"]
    ev = df.reset_index(drop=True)[[TS, ACT, LC, RES]]
    assert r15.highlighter(ev).tolist() == [False, True, False, True, True]
    assert r18.highlighter(ev).tolist() == [False, True, False, True, False]


def test_describe_case():
    df = mk([("c1", A, "2026-01-01", "schedule", None), ("c1", A, "2026-01-02", "complete", "u1"),
             ("c1", A, "2026-01-03", "complete", "u1")])
    txt = ex.describe_case_1518(df, "c1")
    assert "Complete occurrence: 2" in txt and "u1=2" in txt and "schedule=1" in txt
    assert "tidak ditemukan" in ex.describe_case_1518(df, "zz")
