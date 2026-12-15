"""Panel Exercise 11.15 dan 11.18."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from engine import ex_11_15_18

from .panel_base import ResultsPanel


class Panel1518(ResultsPanel):
    KEY = "11.15/11.18"
    TITLE = "Exercise 11.15 & 11.18"
    RUN_TEXT = "Jalankan analisis 11.15 & 11.18"
    SUMMARY_FILE = "ringkasan_11_15_11_18.csv"
    SUMMARY_ROWS = 2
    INTRO = ("11.15: case dengan aktivitas target selesai (lifecycle 'complete') minimal N kali. "
             "11.18: dari itu, minimal N complete oleh resource yang sama (resource kosong tidak dianggap sama). "
             "Tekan tombol jalankan, lalu klik satu baris hasil untuk melihat case dan event buktinya.")

    def build_params(self, frame):
        self.var_act = tk.StringVar(value=ex_11_15_18.ACTIVITY)
        self.var_n = tk.StringVar(value=str(ex_11_15_18.MIN_COMPLETE))
        ttk.Label(frame, text="Aktivitas:").pack(side="left")
        ttk.Entry(frame, textvariable=self.var_act, width=28).pack(side="left", padx=(4, 10))
        ttk.Label(frame, text="Min. complete:").pack(side="left")
        ttk.Entry(frame, textvariable=self.var_n, width=4).pack(side="left", padx=4)

    def read_params(self) -> dict:
        act = self.var_act.get().strip()
        if not act:
            raise ValueError("Nama aktivitas tidak boleh kosong.")
        try:
            n = int(self.var_n.get().strip())
        except ValueError:
            raise ValueError("'Min. complete' harus berupa bilangan bulat >= 1.") from None
        if n < 1:
            raise ValueError("'Min. complete' harus >= 1.")
        return {"activity": act, "n": n}

    def compute(self, df, cases, params):
        return ex_11_15_18.run_all(df, cases, params["activity"], params["n"])

    def describe(self, df, case_id) -> str:
        act = self.used.get("activity") or ex_11_15_18.ACTIVITY
        return ex_11_15_18.describe_case_1518(df, case_id, act)
