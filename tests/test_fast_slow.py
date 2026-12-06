"""Unit test fitur pengembangan pilihan: Analisis Fast vs Slow Cases (Example 11.10)."""
import pandas as pd
import pytest

from engine.columns import ACT, CASE, LC, RES, TS
from engine.fast_slow import compare_fast_slow, DEFAULT_THRESHOLD_DAYS
from engine.overview import case_table


def mk(rows):
    full = [tuple(r) + ("complete", "u1")[len(r) - 3:] for r in rows]
    df = pd.DataFrame(full, columns=[CASE, ACT, TS, LC, RES])
    df[TS] = pd.to_datetime(df[TS], utc=True)
    return df


def test_fast_slow_partitioning():
    # c1: 10 hari (fast)
    # c2: 40 hari (fast)
    # c3: 50 hari (slow)
    # c4: 60 hari (slow)
    df = mk([
        ("c1", "A_Create", "2026-01-01"), ("c1", "O_Accepted", "2026-01-11"),
        ("c2", "A_Create", "2026-01-01"), ("c2", "O_Cancelled", "2026-02-10"),
        ("c3", "A_Create", "2026-01-01"), ("c3", "W_Assess Potential Fraud", "2026-02-15"), ("c3", "O_Refused", "2026-02-20"),
        ("c4", "A_Create", "2026-01-01"), ("c4", "O_Cancelled", "2026-03-02"),
    ])
    cases = case_table(df)
    cmp = compare_fast_slow(df, cases, threshold_days=45.0)

    assert cmp.total_cases == 4
    assert cmp.fast.n_cases == 2
    assert cmp.slow.n_cases == 2
    assert cmp.fast.pct_cases == 50.0
    assert cmp.slow.pct_cases == 50.0

    # Mean days
    # c1 = 10, c2 = 40 -> mean = 25 hari
    assert cmp.fast.mean_days == pytest.approx(25.0)
    # c3 = 50, c4 = 60 -> mean = 55 hari
    assert cmp.slow.mean_days == pytest.approx(55.0)

    # Outcomes
    # Fast: c1 has O_Accepted (1/2 = 50%), c2 has O_Cancelled (1/2 = 50%)
    assert cmp.fast.pct_accepted == pytest.approx(50.0)
    assert cmp.fast.pct_cancelled == pytest.approx(50.0)
    assert cmp.fast.pct_refused == 0.0

    # Slow: c3 has O_Refused and Fraud Assess, c4 has O_Cancelled
    assert cmp.slow.pct_refused == pytest.approx(50.0)
    assert cmp.slow.pct_fraud_assess == pytest.approx(50.0)
    assert cmp.slow.pct_cancelled == pytest.approx(50.0)

    # DataFrame conversion (general-purpose: 9 base metrics + up to 3 top activities)
    tbl = cmp.to_dataframe()
    assert len(tbl) >= 9
    assert "Cepat (< 45 hr)" in tbl.columns
    assert "Lambat (>= 45 hr)" in tbl.columns

    # Insights exist
    assert len(cmp.insights) >= 2


def test_fast_slow_semua_fast():
    df = mk([("c1", "A_Create", "2026-01-01"), ("c1", "O_Accepted", "2026-01-05")])
    cmp = compare_fast_slow(df, threshold_days=45.0)
    assert cmp.fast.n_cases == 1
    assert cmp.slow.n_cases == 0
    assert cmp.slow.mean_days == 0.0


def test_fast_slow_semua_slow():
    df = mk([("c1", "A_Create", "2026-01-01"), ("c1", "O_Accepted", "2026-03-01")])  # ~59 hari
    cmp = compare_fast_slow(df, threshold_days=45.0)
    assert cmp.fast.n_cases == 0
    assert cmp.slow.n_cases == 1
    assert cmp.slow.mean_days > 45.0
