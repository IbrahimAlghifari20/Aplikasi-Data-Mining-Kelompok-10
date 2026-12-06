"""Unit test Tahap 1 (log sintetis)."""
import pandas as pd
import pytest

from engine.columns import ACT, CASE, LC, RES, TS
from engine.loader import prepare_dataframe, validate_dataframe
from engine.overview import (activity_frequency, build_overview, case_events,
                             case_table, format_days)


def mk(rows):
    """rows: (case, activity, timestamp, lifecycle, resource)"""
    df = pd.DataFrame(rows, columns=[CASE, ACT, TS, LC, RES])
    df[TS] = pd.to_datetime(df[TS], utc=True)
    return df


@pytest.fixture
def log():
    return mk([
        ("c1", "A_Create", "2026-01-01 00:00", "complete", "u1"),
        ("c1", "O_Accepted", "2026-01-03 00:00", "complete", "u2"),
        ("c1", "O_Accepted", "2026-01-05 00:00", "complete", "u2"),
        ("c2", "A_Create", "2026-01-02 00:00", "complete", None),
        ("c2", "O_Refused", "2026-01-03 12:00", "complete", "u1"),
        ("c3", "A_Create", "2026-01-10 00:00", "complete", "u1"),   # 1 event -> 0 hari
    ])


def test_validate_ok(log):
    rep = validate_dataframe(log)
    assert rep.ok and rep.n_cases == 3 and rep.n_events == 6
    assert rep.has_lifecycle and rep.has_resource
    assert any("resource" in w for w in rep.warnings)  # ada resource kosong


@pytest.mark.parametrize("missing", [CASE, ACT, TS])
def test_validate_atribut_wajib_hilang(log, missing):
    rep = validate_dataframe(log.drop(columns=[missing]))
    assert not rep.ok and missing in rep.errors[0]


def test_validate_log_kosong(log):
    assert not validate_dataframe(log.iloc[0:0]).ok


def test_validate_tanpa_lifecycle_resource_hanya_warning(log):
    rep = validate_dataframe(log.drop(columns=[LC, RES]))
    assert rep.ok and not rep.has_lifecycle and not rep.has_resource
    assert len(rep.warnings) >= 2


def test_case_table_durasi_dalam_hari(log):
    t = case_table(log).set_index("case_id")
    assert t.loc["c1", "duration_days"] == pytest.approx(4.0)
    assert t.loc["c2", "duration_days"] == pytest.approx(1.5)
    assert t.loc["c3", "duration_days"] == 0.0
    assert t.loc["c1", "n_events"] == 3


def test_durasi_tidak_bergantung_urutan_baris(log):
    shuffled = log.sample(frac=1, random_state=1)
    a = case_table(log).set_index("case_id")["duration_days"]
    b = case_table(shuffled).set_index("case_id")["duration_days"].reindex(a.index)
    assert a.equals(b)


def test_overview(log):
    ov = build_overview(log)
    assert (ov.n_cases, ov.n_events, ov.n_activities) == (3, 6, 3)
    assert ov.mean_cycle_days == pytest.approx((4 + 1.5 + 0) / 3)
    assert ov.lifecycle_values == ["complete"]
    assert ov.n_resources == 2          # None tidak dihitung sebagai resource
    assert ov.n_cases_bad_duration == 0


def test_activity_frequency(log):
    f = activity_frequency(log).set_index("activity")
    assert f.loc["O_Accepted", "n_events"] == 2
    assert f.loc["O_Accepted", "n_cases"] == 1      # case dihitung sekali
    assert f.loc["A_Create", "n_cases"] == 3


def test_prepare_pertahankan_urutan_event_dalam_case():
    df = mk([
        ("c2", "X", "2026-01-01", "complete", "u"),
        ("c1", "B", "2026-01-01", "complete", "u"),   # timestamp sama
        ("c1", "A", "2026-01-01", "complete", "u"),
        ("c2", "Y", "2026-01-02", "complete", "u"),
    ])
    out = prepare_dataframe(df)
    assert out[out[CASE] == "c1"][ACT].tolist() == ["B", "A"]
    assert out[out[CASE] == "c2"][ACT].tolist() == ["X", "Y"]


def test_case_events(log):
    ev = case_events(log, "c1")
    assert ev["no"].tolist() == [1, 2, 3]
    assert ev[ACT].tolist() == ["A_Create", "O_Accepted", "O_Accepted"]
    assert case_events(log, "tidak-ada").empty


def test_format_days():
    assert "1 hari 12 jam 0 menit" in format_days(1.5)
    assert format_days(float("nan")) == "-"
