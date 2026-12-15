"""Unit test visualisasi Petri net (scene, SVG, PNG) serta mode DFG & resource statistics."""
import os

import pandas as pd

from engine.columns import ACT, CASE, LC, RES, TS
from engine.dfg import build_dfg, simplify
from engine.discovery import discover_and_evaluate
from engine.mapscene import build_scene, scene_to_png
from engine.overview import resource_frequency
from engine.petrinet_scene import build_petri_scene, petri_to_png, petri_to_svg


def _sample_df():
    rows = [
        ("c1", "A", "2026-01-01 08:00", "complete", "u1"),
        ("c1", "B", "2026-01-01 09:00", "complete", "u2"),
        ("c1", "D", "2026-01-01 10:00", "complete", "u1"),
        ("c2", "A", "2026-01-02 08:00", "complete", "u1"),
        ("c2", "C", "2026-01-02 11:00", "complete", "u3"),
        ("c2", "D", "2026-01-02 12:00", "complete", "u1"),
        ("c3", "A", "2026-01-03 08:00", "complete", None),
        ("c3", "D", "2026-01-03 09:00", "complete", "u2"),
    ]
    df = pd.DataFrame(rows, columns=[CASE, ACT, TS, LC, RES])
    df[TS] = pd.to_datetime(df[TS], utc=True)
    return df


def test_petri_scene_lr_tb_and_exports(tmp_path):
    df = _sample_df()
    res = discover_and_evaluate(df, algorithm="inductive", noise_threshold=0.0)

    for direction in ("LR", "TB"):
        sc = build_petri_scene(res.net, res.im, res.fm, direction=direction)
        assert len(sc.nodes) == res.n_places + res.n_transitions
        assert len(sc.arcs) == res.n_arcs
        assert sc.width > 0 and sc.height > 0
        assert any(n.im_tokens > 0 for n in sc.nodes)
        assert any(n.fm_tokens > 0 for n in sc.nodes)
        assert any(n.kind == "silent" for n in sc.nodes)

        svg = petri_to_svg(sc, "Test Petri Net")
        assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
        assert "τ" in svg

        png_path = os.path.join(tmp_path, f"petri_{direction}.png")
        petri_to_png(sc, png_path, scale=1.5)
        with open(png_path, "rb") as f:
            assert f.read(8).startswith(b"\x89PNG\r\n\x1a\n")


def test_dfg_cases_median_modes_and_png_export(tmp_path):
    df = _sample_df()
    g = simplify(build_dfg(df), 100, 100)
    assert "median_sec" in g.edges.columns

    for mode in ("freq", "cases", "time", "median"):
        sc = build_scene(g, mode=mode)
        assert len(sc.nodes) == 6
        assert len(sc.edges) == len(g.edges)

    png_path = os.path.join(tmp_path, "dfg.png")
    scene_to_png(build_scene(g, "cases"), png_path)
    with open(png_path, "rb") as f:
        assert f.read(8).startswith(b"\x89PNG\r\n\x1a\n")


def test_resource_frequency():
    df = _sample_df()
    rf = resource_frequency(df).set_index("resource")
    assert rf.loc["u1", "n_events"] == 4
    assert rf.loc["u1", "n_cases"] == 2
    assert rf.loc["u2", "n_events"] == 2
    assert "None" not in rf.index
