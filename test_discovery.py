"""Unit test Tahap 2: Process Discovery (Alpha & Inductive Miner), Soundness, dan 4 Dimensi Kualitas."""
import pandas as pd
import pytest

from engine.columns import ACT, CASE, LC, RES, TS
from engine.discovery import (
    check_model_soundness,
    discover_and_evaluate,
    evaluate_model_quality,
    prepare_discovery_log,
)
from engine.report import build_discovery_html


def _mk_sepsis_like():
    rows = [
        ("p1", "ER Registration", "2026-01-01 08:00", "complete", "ER"),
        ("p1", "ER Triage", "2026-01-01 08:10", "complete", "ER"),
        ("p1", "Leucocytes", "2026-01-01 09:00", "complete", "Lab"),
        ("p1", "Release A", "2026-01-02 10:00", "complete", "Ward"),
        ("p2", "ER Registration", "2026-01-03 08:00", "complete", "ER"),
        ("p2", "ER Triage", "2026-01-03 08:15", "complete", "ER"),
        ("p2", "CRP", "2026-01-03 09:00", "complete", "Lab"),
        ("p2", "Release A", "2026-01-04 10:00", "complete", "Ward"),
        # p3 melewati lab (memicu skip / silent transition di Inductive, potensi not-sound di Alpha)
        ("p3", "ER Registration", "2026-01-05 08:00", "complete", "ER"),
        ("p3", "ER Triage", "2026-01-05 08:12", "complete", "ER"),
        ("p3", "Release A", "2026-01-05 12:00", "complete", "Ward"),
        # p4 melakukan pengulangan Leucocytes (loop)
        ("p4", "ER Registration", "2026-01-06 08:00", "complete", "ER"),
        ("p4", "ER Triage", "2026-01-06 08:10", "complete", "ER"),
        ("p4", "Leucocytes", "2026-01-06 09:00", "complete", "Lab"),
        ("p4", "Leucocytes", "2026-01-06 11:00", "complete", "Lab"),
        ("p4", "Release A", "2026-01-07 10:00", "complete", "Ward"),
    ]
    df = pd.DataFrame(rows, columns=[CASE, ACT, TS, LC, RES])
    df[TS] = pd.to_datetime(df[TS], utc=True)
    return df


def test_alpha_miner_discovery_and_not_sound_tuple_handling():
    df = _mk_sepsis_like()
    res = discover_and_evaluate(df, algorithm="alpha")
    assert res.algorithm == "alpha"
    assert res.n_cases == 4 and res.n_events == len(df)
    assert res.discovery_sec >= 0.0
    assert res.n_places > 0 and res.n_transitions > 0 and res.n_arcs > 0
    # Alpha tidak dapat memodelkan skip dengan baik -> umumnya Not Sound (memastikan tuple False tidak terbaca True!)
    assert res.soundness.status in ("Sound", "Not Sound")
    assert res.soundness.is_sound is (res.soundness.status == "Sound")
    assert res.soundness.is_sound is False
    assert res.soundness.diagnostics

    # 4 metrik kualitas harus berupa float valid
    for mv in (res.fitness, res.precision, res.generalization, res.simplicity):
        assert mv.value is not None and 0.0 <= mv.value <= 1.0
        assert mv.display != "N/A"


def test_inductive_miner_baseline_sound_and_metrics():
    df = _mk_sepsis_like()
    res = discover_and_evaluate(df, algorithm="inductive", noise_threshold=0.0)
    assert res.algorithm == "inductive"
    assert res.parameters["noise_threshold"] == 0.0
    assert res.n_silent_transitions >= 1
    assert res.soundness.status == "Sound"
    assert res.soundness.is_sound is True
    assert res.fitness.value == pytest.approx(1.0)
    for mv in (res.fitness, res.precision, res.generalization, res.simplicity):
        assert mv.value is not None and 0.0 <= mv.value <= 1.0


def test_metric_failure_returns_na_not_zero(monkeypatch):
    import pm4py

    df = _mk_sepsis_like()
    res = discover_and_evaluate(df, algorithm="inductive", noise_threshold=0.0)

    def boom(*_args, **_kwargs):
        raise RuntimeError("Simulasi kegagalan metrik")

    monkeypatch.setattr(pm4py, "check_soundness", boom)
    monkeypatch.setattr(pm4py, "precision_token_based_replay", boom)

    snd = check_model_soundness(res.net, res.im, res.fm)
    assert snd.status == "N/A" and snd.is_sound is None and "RuntimeError" in snd.error

    qual = evaluate_model_quality(df, res.net, res.im, res.fm)
    assert qual["precision"].value is None
    assert qual["precision"].display == "N/A"
    assert "Simulasi kegagalan metrik" in qual["precision"].error
    assert qual["fitness"].value is not None


def test_only_complete_filter_and_validation_errors():
    df = _mk_sepsis_like()
    df.loc[0, LC] = "start"
    filtered = prepare_discovery_log(df, only_complete=True)
    assert len(filtered) == len(df) - 1

    df_none = df.copy()
    df_none[LC] = "start"
    with pytest.raises(ValueError, match="Tidak ada event valid"):
        prepare_discovery_log(df_none, only_complete=True)

    with pytest.raises(ValueError, match="Algoritma tidak dikenal"):
        discover_and_evaluate(df, algorithm="heuristics")

    with pytest.raises(ValueError, match="noise_threshold"):
        discover_and_evaluate(df, algorithm="inductive", noise_threshold=1.5)


def test_export_dataframe_and_html_report():
    df = _mk_sepsis_like()
    res = discover_and_evaluate(df, algorithm="inductive", noise_threshold=0.0, subset_label="Subset test")
    tbl = res.to_summary_dataframe()
    assert len(tbl) == 1
    assert tbl.loc[0, "algoritma"] == "Inductive Miner"
    assert tbl.loc[0, "soundness"] == "Sound"
    assert tbl.loc[0, "cakupan_log"] == "Subset test"

    html = build_discovery_html(res, {"File": "sepsis_test.xes"})
    assert "Inductive Miner" in html and "Sound" in html and "sepsis_test.xes" in html
