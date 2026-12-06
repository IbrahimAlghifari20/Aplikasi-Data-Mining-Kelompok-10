"""Unit test modul Analisis Pola & Kinerja general-purpose (engine.patterns)."""
import pandas as pd
import pytest

from engine.columns import ACT, CASE, LC, RES, TS
from engine.overview import case_table
from engine.patterns import (
    analyze_contains,
    analyze_endpoint,
    analyze_rework,
    analyze_sequence,
    summarize_all_outcomes,
)


def _sample_log():
    rows = [
        ("c1", "Start", "2026-01-01 08:00", "complete", "u1", "G1"),
        ("c1", "Check", "2026-01-01 09:00", "start", "u1", "G1"),
        ("c1", "Check", "2026-01-01 10:00", "complete", "u1", "G1"),
        ("c1", "Check", "2026-01-01 11:00", "complete", "u1", "G1"),
        ("c1", "Approve", "2026-01-02 08:00", "complete", "u2", "G1"),

        ("c2", "Start", "2026-01-03 08:00", "complete", "u1", "G1"),
        ("c2", "Check", "2026-01-03 09:00", "complete", "u1", "G1"),
        ("c2", "Check", "2026-01-03 10:00", "complete", "u2", "G1"),
        ("c2", "Cancel", "2026-01-03 11:00", "complete", "u2", "G1"),
        ("c2", "Approve", "2026-01-04 08:00", "complete", "u2", "G2"),

        ("c3", "Start", "2026-01-05 08:00", "complete", "u1", "G1"),
        ("c3", "Cancel", "2026-01-05 09:00", "complete", "u1", "G1"),
    ]
    df = pd.DataFrame(rows, columns=[CASE, ACT, TS, LC, RES, "BatchID"])
    df[TS] = pd.to_datetime(df[TS], utc=True)
    return df


def test_contains_and_endpoint_and_summary():
    df = _sample_log()
    cases = case_table(df)

    r_con = analyze_contains(df, cases, "Cancel")
    assert r_con.n_cases == 2 and sorted(r_con.case_ids) == ["c2", "c3"]

    r_end = analyze_endpoint(df, cases, "Cancel")
    assert r_end.n_cases == 1 and r_end.case_ids == ["c3"]
    assert any("BUKAN sebagai event terakhir" in n for n in r_end.notes)

    tbl = summarize_all_outcomes(df, cases).set_index("activity")
    assert tbl.loc["Approve", "cases_contains"] == 2
    assert tbl.loc["Approve", "cases_endpoint"] == 2
    assert tbl.loc["Cancel", "cases_contains"] == 2
    assert tbl.loc["Cancel", "cases_endpoint"] == 1


def test_rework_with_lifecycle_options():
    df = _sample_log()
    cases = case_table(df)

    # complete only: c1 (2x complete by u1), c2 (2x complete by u1, u2)
    res_comp = analyze_rework(df, cases, "Check", min_count=2, lifecycle_filter="complete")
    assert len(res_comp) == 2
    assert sorted(res_comp[0].case_ids) == ["c1", "c2"]
    assert res_comp[1].case_ids == ["c1"]  # same resource only c1

    # all lifecycle: c1 has 3x Check, c2 has 2x Check
    res_all = analyze_rework(df, cases, "Check", min_count=3, lifecycle_filter="(semua)")
    assert res_all[0].case_ids == ["c1"]
    assert res_all[1].case_ids == ["c1"]


def test_sequence_eventually_directly_and_group_col():
    df = _sample_log()
    cases = case_table(df)

    # Start -> Approve: eventually in c1 and c2 (2 cases), directly in 0 cases
    r_ev, grp = analyze_sequence(df, cases, "Start", "Approve", mode="eventually", group_col="BatchID")
    assert r_ev.n_cases == 2 and sorted(r_ev.case_ids) == ["c1", "c2"]
    assert grp["used"] is True and grp["n_same"] == 1 and grp["n_diff"] == 1

    r_dir, _ = analyze_sequence(df, cases, "Start", "Approve", mode="directly")
    assert r_dir.n_cases == 0

    r_dir2, _ = analyze_sequence(df, cases, "Cancel", "Approve", mode="directly")
    assert r_dir2.n_cases == 1 and r_dir2.case_ids == ["c2"]
