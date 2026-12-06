"""Tab Overview & Statistik (ala Disco): KPI ringkas, grafik distribusi, tabel aktivitas & resource."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from engine.overview import activity_frequency, format_days, resource_frequency
from engine.stats import histogram, monthly_cases

from .charts import BarChart
from .widgets import SortableTree, fmt


class PanelOverview(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app

        # --- Strip Kartu KPI
        kpi_row = ttk.Frame(self)
        kpi_row.pack(fill="x", pady=(0, 8))
        self._kpis: dict[str, ttk.Label] = {}
        cards = [
            ("cases", "Total Case"),
            ("events", "Total Event"),
            ("acts", "Aktivitas Unik"),
            ("res", "Resource Unik"),
            ("mean", "Mean Cycle Time"),
            ("median", "Median Cycle Time"),
        ]
        for key, title in cards:
            card = ttk.LabelFrame(kpi_row, text=title, padding=(10, 4))
            card.pack(side="left", fill="x", expand=True, padx=3)
            lbl = ttk.Label(card, text="-", font=("TkDefaultFont", 12, "bold"), foreground="#1565c0")
            lbl.pack(anchor="w")
            self._kpis[key] = lbl

        self.lbl_sub = ttk.Label(self, text="Muat file event log untuk melihat statistik lengkap.",
                                 foreground="#455a64", wraplength=1080, justify="left")
        self.lbl_sub.pack(anchor="w", pady=(0, 6))

        # --- Split: Kiri (Tabel Aktivitas & Resource) | Kanan (3 Grafik)
        pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True)

        left = ttk.Notebook(pw)
        pw.add(left, weight=3)

        t_act = ttk.Frame(left, padding=4)
        left.add(t_act, text="Frekuensi Aktivitas")
        self.act_tree = SortableTree(
            t_act, ["activity", "n_events", "n_cases"],
            {"activity": 320, "n_events": 100, "n_cases": 100},
        )
        self.act_tree.pack(fill="both", expand=True)

        t_res = ttk.Frame(left, padding=4)
        left.add(t_res, text="Frekuensi Resource")
        self.res_tree = SortableTree(
            t_res, ["resource", "n_events", "pct_events", "n_cases"],
            {"resource": 220, "n_events": 100, "pct_events": 90, "n_cases": 100},
        )
        self.res_tree.pack(fill="both", expand=True)

        right = ttk.Frame(pw, padding=(8, 0, 0, 0))
        pw.add(right, weight=2)
        self.ch_month = BarChart(right, "Case dimulai per bulan")
        self.ch_dur = BarChart(right, "Distribusi durasi case (hari)", color="#2e7d32")
        self.ch_ev = BarChart(right, "Distribusi jumlah event per case", color="#ef6c00")
        for ch in (self.ch_month, self.ch_dur, self.ch_ev):
            ch.pack(fill="both", expand=True, pady=(0, 6))

    def refresh(self, df, cases, ov, freq_act):
        self._kpis["cases"].config(text=f"{ov.n_cases:,}")
        self._kpis["events"].config(text=f"{ov.n_events:,}")
        self._kpis["acts"].config(text=f"{ov.n_activities:,}")
        self._kpis["res"].config(text=f"{ov.n_resources:,}")
        self._kpis["mean"].config(text=f"{ov.mean_cycle_days:.2f} hr")
        self._kpis["median"].config(text=f"{ov.median_cycle_days:.2f} hr")

        lc = ", ".join(ov.lifecycle_values) or "(tidak ada atribut lifecycle)"
        sub = (
            f"Rentang waktu: {ov.first_ts} s/d {ov.last_ts}   |   "
            f"Min / Maks cycle time: {ov.min_cycle_days:.4f} / {ov.max_cycle_days:.4f} hari   |   "
            f"Mean: {format_days(ov.mean_cycle_days)}   |   Lifecycle: {lc}"
        )
        if ov.n_cases_bad_duration:
            sub += f"   |   Catatan: {ov.n_cases_bad_duration} case tanpa timestamp valid dikecualikan."
        self.lbl_sub.config(text=sub)

        self.act_tree.fill([tuple(fmt(v) for v in row) for row in freq_act.itertuples(index=False, name=None)])
        freq_res = resource_frequency(df)
        self.res_tree.fill([
            (str(r.resource), f"{int(r.n_events):,}", f"{r.pct_events:.2f}%", f"{int(r.n_cases):,}")
            for r in freq_res.itertuples(index=False)
        ])

        self.ch_month.set(*monthly_cases(cases))
        self.ch_dur.set(*histogram(cases["duration_days"], bins=10, fmt="{:.1f}"))
        self.ch_ev.set(*histogram(cases["n_events"], bins=10, fmt="{:.0f}"))
