"""Tes mesin process mining umum: impor CSV, varian, DFG, layout, filter, SVG."""
import os
import tempfile

import pandas as pd

from engine.columns import ACT, CASE, LC, RES, TS
from engine.dfg import END, START, build_dfg, simplify
from engine.filters import FilterSpec, apply_filters, parse_date
from engine.importer import guess_mapping, load_csv
from engine.layout import layered_layout
from engine.loader import XesLoadError
from engine.mapscene import build_scene, scene_to_svg
from engine.overview import case_table
from engine.stats import histogram, monthly_cases
from engine.variants import variant_table

CSV = """Case ID;Activity;Complete Timestamp;User;Extra
c1;A;2026-01-01 08:00;u1;x
c1;B;2026-01-01 09:00;u2;x
c1;C;2026-01-02 09:00;u1;x
c2;A;2026-02-01 08:00;u1;x
c2;B;2026-02-01 10:00;u1;x
c2;C;2026-02-03 10:00;u2;x
c3;A;2026-02-05 08:00;u1;x
c3;C;2026-02-05 09:00;u1;x
c4;A;2026-03-01 08:00;u1;x
c4;B;2026-03-01 08:30;u1;x
c4;B;2026-03-01 09:00;u1;x
c4;C;2026-03-02 09:00;u1;x
"""


def _csv_log():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "log.csv")
        with open(p, "w", encoding="utf-8") as f:
            f.write(CSV)
        m = guess_mapping(pd.read_csv(p, sep=";", nrows=2).columns)
        return load_csv(p, m)


def test_guess_mapping_and_load():
    df, rep = _csv_log()
    assert rep.ok and rep.n_cases == 4 and rep.n_events == 12
    assert {CASE, ACT, TS, RES}.issubset(df.columns) and LC not in df.columns
    assert str(df[TS].dt.tz) == "UTC"
    assert df.loc[df[CASE] == "c1", ACT].tolist() == ["A", "B", "C"]


def test_load_csv_rejects_bad_mapping():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "l.csv")
        with open(p, "w") as f:
            f.write(CSV)
        for bad in ({CASE: "Case ID", ACT: "Case ID", TS: "Complete Timestamp"},
                    {CASE: "Case ID", ACT: "Activity"},
                    {CASE: "Case ID", ACT: "Nope", TS: "Complete Timestamp"}):
            try:
                load_csv(p, bad, sep=";")
            except XesLoadError:
                continue
            raise AssertionError("harus gagal")


def test_variants():
    df, _ = _csv_log()
    vt = variant_table(df)
    assert vt["n_cases"].tolist() == [2, 1, 1]            # ABC x2, AC, ABBC
    assert vt.loc[0, "trace"] == ("A", "B", "C")
    assert abs(vt["pct"].sum() - 100) < 1e-9 and abs(vt["cum_pct"].iloc[-1] - 100) < 1e-9
    assert abs(vt.loc[0, "mean_days"] - ((1 + 1 / 24) + (2 + 2 / 24)) / 2) < 1e-9   # c1 = 1 hari 1 jam, c2 = 2 hari 2 jam


def test_dfg_counts_and_times():
    df, _ = _csv_log()
    g = build_dfg(df)
    e = {(r.src, r.dst): r for r in g.edges.itertuples(index=False)}
    assert e[("A", "B")].count == 3 and e[("B", "C")].count == 3
    assert e[("A", "C")].count == 1 and e[("B", "B")].count == 1
    assert e[(START, "A")].count == 4 and e[("C", END)].count == 4
    # A->B: 1 jam, 2 jam, 0.5 jam -> rata-rata 3.5/3 jam
    assert abs(e[("A", "B")].mean_sec - 3.5 / 3 * 3600) < 1e-6
    n = g.nodes.set_index("activity")
    assert n.loc["B", "n_events"] == 4 and n.loc["B", "n_cases"] == 3


def test_dfg_only_complete():
    df, _ = _csv_log()
    df[LC] = ["start", "complete"] * 6
    g = build_dfg(df, only_complete=True)
    assert g.nodes["n_events"].sum() == 6


def test_simplify_keeps_connected():
    df, _ = _csv_log()
    g = build_dfg(df)
    s = simplify(g, act_pct=100, path_pct=1)
    ins = set(s.edges["dst"]); outs = set(s.edges["src"])
    for a in s.nodes["activity"]:
        assert a in ins and a in outs                      # tidak ada simpul yatim
    s2 = simplify(g, act_pct=30, path_pct=100)
    assert len(s2.nodes) == 1 and s2.nodes.loc[0, "activity"] in ("B", "A", "C")


def test_layout_handles_cycle_and_orders_layers():
    edges = [(START, "A", 5), ("A", "B", 5), ("B", "C", 5), ("C", "A", 2), ("C", END, 5), ("A", "A", 1)]
    layers, back = layered_layout([START, "A", "B", "C", END], edges)
    order = [n for lay in layers for n in lay]
    assert order[0] == START and order[-1] == END
    assert ("C", "A") in back
    idx = {n: i for i, lay in enumerate(layers) for n in lay}
    assert idx["A"] < idx["B"] < idx["C"] < idx[END]


def test_scene_and_svg():
    df, _ = _csv_log()
    g = simplify(build_dfg(df), 100, 100)
    for mode in ("freq", "time"):
        sc = build_scene(g, mode)
        assert len(sc.nodes) == 5 and len(sc.edges) == len(g.edges)
        assert sc.width > 0 and sc.height > 0
        svg = scene_to_svg(sc)
        assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>") and "marker-end" in svg
    xs = [n.x for n in sc.nodes]
    assert all(0 <= x <= sc.width for x in xs)


def test_filters():
    df, _ = _csv_log()
    assert apply_filters(df, FilterSpec()) is df
    f = apply_filters(df, FilterSpec(start_from=parse_date("2026-02-01"), start_to=parse_date("2026-02-28", end=True)))
    assert sorted(f[CASE].unique()) == ["c2", "c3"]
    assert sorted(apply_filters(df, FilterSpec(min_events=4))[CASE].unique()) == ["c4"]
    assert sorted(apply_filters(df, FilterSpec(min_days=1.5))[CASE].unique()) == ["c2"]
    assert sorted(apply_filters(df, FilterSpec(activities=("B",), act_mode="none"))[CASE].unique()) == ["c3"]
    assert sorted(apply_filters(df, FilterSpec(activities=("B", "C"), act_mode="all"))[CASE].unique()) == ["c1", "c2", "c4"]
    top = apply_filters(df, FilterSpec(top_variants=1))
    assert sorted(top[CASE].unique()) == ["c1", "c2"]
    only = apply_filters(df, FilterSpec(variants=(("A", "C"),)))
    assert only[CASE].unique().tolist() == ["c3"]
    assert apply_filters(df, FilterSpec(min_events=99)).empty
    assert parse_date("") is None


def test_stats():
    df, _ = _csv_log()
    labels, vals = monthly_cases(case_table(df))
    assert labels == ["2026-01", "2026-02", "2026-03"] and vals == [1, 2, 1]
    lab, cnt = histogram(case_table(df)["duration_days"], bins=3)
    assert sum(cnt) == 4 and len(lab) == 3
